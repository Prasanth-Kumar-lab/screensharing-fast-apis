import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from bson import ObjectId

from database import (
    admins_collection,
    devices_collection,
    settings_collection,
    twilio_calls_collection,
    twilio_numbers_collection,
)

try:
    import httpx
except Exception:
    httpx = None


DEFAULT_PUBLIC_BASE_URL = os.getenv(
    "PUBLIC_BASE_URL", "https://screensharing-fast-apis-ljg3.onrender.com"
).rstrip("/")


def normalize_phone_digits(raw: Optional[str]) -> str:
    if not raw:
        return ""
    s = str(raw).strip()
    if s.lower().startswith("client:"):
        s = s[7:]
    if s.lower().startswith("sip:"):
        s = s[4:].split("@", 1)[0]
    return re.sub(r"\D+", "", s)


def format_e164(raw: Optional[str], default_country_code: str = "91") -> str:
    digits = normalize_phone_digits(raw)
    if not digits:
        return ""
    if str(raw or "").strip().startswith("+"):
        return f"+{digits}"
    if len(digits) == 10 and default_country_code:
        return f"+{default_country_code}{digits}"
    return f"+{digits}"


def build_ussd_code(virtual_number: str, mode: str = "all", action: str = "enable") -> str:
    clean_num = format_e164(virtual_number)
    mode_norm = (mode or "all").strip().lower()
    prefix_map = {
        "all": "21",
        "unconditional": "21",
        "busy": "67",
        "no_answer": "61",
        "unanswered": "61",
        "unreachable": "62",
    }
    code_num = prefix_map.get(mode_norm, "21")
    if action == "disable":
        return f"##{code_num}#"
    return f"**{code_num}*{clean_num}#"


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def generate_twilio_voice_jwt(
    account_sid: str,
    api_key_sid: str,
    api_key_secret: str,
    identity: str,
    twiml_app_sid: str = "",
    push_credential_sid: str = "",
    ttl_seconds: int = 86400,
) -> str:
    now = int(time.time())
    header = {"cty": "twilio-fpa;v=1", "typ": "JWT", "alg": "HS256"}
    voice_grant: Dict[str, Any] = {"incoming": {"allow": True}}
    if twiml_app_sid:
        voice_grant["outgoing"] = {"application_sid": twiml_app_sid}
    if push_credential_sid:
        voice_grant["push_credential_sid"] = push_credential_sid

    payload = {
        "jti": f"{api_key_sid}-{now}-{secrets.token_hex(4)}",
        "iss": api_key_sid,
        "sub": account_sid,
        "iat": now,
        "nbf": now,
        "exp": now + ttl_seconds,
        "grants": {
            "identity": identity,
            "voice": voice_grant,
        },
    }
    signing_input = f"{_b64url(json.dumps(header, separators=(',', ':')).encode('utf-8'))}.{_b64url(json.dumps(payload, separators=(',', ':')).encode('utf-8'))}"
    sig = hmac.new(api_key_secret.encode("utf-8"), signing_input.encode("utf-8"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url(sig)}"


async def get_twilio_config() -> Dict[str, Any]:
    settings_doc = await settings_collection.find_one({"_id": "app_settings"}) or {}
    db_cfg = settings_doc.get("twilio") if isinstance(settings_doc.get("twilio"), dict) else {}

    account_sid = str(db_cfg.get("accountSid") or os.getenv("TWILIO_ACCOUNT_SID") or "").strip()
    auth_token = str(db_cfg.get("authToken") or os.getenv("TWILIO_AUTH_TOKEN") or "").strip()
    api_key_sid = str(db_cfg.get("apiKeySid") or os.getenv("TWILIO_API_KEY_SID") or "").strip()
    api_key_secret = str(db_cfg.get("apiKeySecret") or os.getenv("TWILIO_API_KEY_SECRET") or "").strip()
    twiml_app_sid = str(db_cfg.get("twimlAppSid") or os.getenv("TWILIO_TWIML_APP_SID") or "").strip()
    push_credential_sid = str(db_cfg.get("pushCredentialSid") or os.getenv("TWILIO_PUSH_CREDENTIAL_SID") or "").strip()
    country_iso = str(db_cfg.get("countryIso") or os.getenv("TWILIO_COUNTRY_ISO") or "US").strip().upper() or "US"
    number_type = str(db_cfg.get("numberType") or os.getenv("TWILIO_NUMBER_TYPE") or "local").strip().lower() or "local"
    public_base_url = str(db_cfg.get("publicBaseUrl") or DEFAULT_PUBLIC_BASE_URL).strip().rstrip("/") or DEFAULT_PUBLIC_BASE_URL
    forwarding_mode = str(db_cfg.get("defaultForwardingMode") or "all").strip().lower() or "all"

    return {
        "accountSid": account_sid,
        "authToken": auth_token,
        "apiKeySid": api_key_sid,
        "apiKeySecret": api_key_secret,
        "twimlAppSid": twiml_app_sid,
        "pushCredentialSid": push_credential_sid,
        "countryIso": country_iso,
        "numberType": number_type,
        "publicBaseUrl": public_base_url,
        "defaultForwardingMode": forwarding_mode,
        "configured": bool(account_sid and auth_token),
    }


async def _update_twilio_settings_fields(updates: Dict[str, Any]):
    settings_doc = await settings_collection.find_one({"_id": "app_settings"}) or {}
    twilio_cfg = settings_doc.get("twilio") if isinstance(settings_doc.get("twilio"), dict) else {}
    twilio_cfg.update(updates)
    await settings_collection.update_one(
        {"_id": "app_settings"},
        {"$set": {"twilio": twilio_cfg, "updatedAt": datetime.now(timezone.utc)}},
        upsert=True,
    )


async def _twilio_request(
    method: str,
    path: str,
    cfg: Optional[Dict[str, Any]] = None,
    form_data: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Dict[str, Any]]:
    cfg = cfg or await get_twilio_config()
    sid = cfg["accountSid"]
    token = cfg["authToken"]
    if not sid or not token:
        return 400, {"message": "Twilio Account SID and Auth Token are not configured."}

    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}{path}"

    if httpx is not None:
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.request(
                    method=method.upper(),
                    url=url,
                    auth=(sid, token),
                    data=form_data if form_data is not None else None,
                    params=params,
                )
                try:
                    data = resp.json() if resp.text else {}
                except Exception:
                    data = {"raw": resp.text}
                return resp.status_code, data if isinstance(data, dict) else {"data": data}
        except Exception as e:
            return 502, {"message": str(e)}

    def _sync_call() -> Tuple[int, Dict[str, Any]]:
        full_url = url
        if params:
            q = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
            full_url = f"{url}?{q}"
        body = urllib.parse.urlencode(form_data).encode("utf-8") if form_data is not None else None
        req = urllib.request.Request(full_url, data=body, method=method.upper())
        token_b64 = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
        req.add_header("Authorization", f"Basic {token_b64}")
        if body is not None:
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as he:
            raw = he.read().decode("utf-8", errors="ignore")
            try:
                return he.code, json.loads(raw) if raw else {"message": str(he)}
            except Exception:
                return he.code, {"message": raw or str(he)}
        except Exception as exc:
            return 502, {"message": str(exc)}

    return await asyncio.to_thread(_sync_call)


async def ensure_twilio_infrastructure(cfg: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], Optional[str]]:
    cfg = cfg or await get_twilio_config()
    if not cfg["configured"]:
        return cfg, "Twilio Account SID & Auth Token are not configured yet."

    voice_url = f"{cfg['publicBaseUrl']}/api/twilio/voice"
    status_url = f"{cfg['publicBaseUrl']}/api/twilio/status"
    updates: Dict[str, Any] = {}

    # 1. Ensure TwiML Application (AP...)
    app_sid = cfg.get("twimlAppSid") or ""
    if app_sid:
        sc, _ = await _twilio_request(
            "POST",
            f"/Applications/{app_sid}.json",
            cfg=cfg,
            form_data={
                "VoiceUrl": voice_url,
                "VoiceMethod": "POST",
                "StatusCallback": status_url,
                "StatusCallbackMethod": "POST",
            },
        )
        if not (200 <= sc < 300):
            app_sid = ""

    if not app_sid:
        sc, apps_resp = await _twilio_request(
            "GET",
            "/Applications.json",
            cfg=cfg,
            params={"FriendlyName": "ScreenShare Call Forwarding", "PageSize": 10},
        )
        if 200 <= sc < 300:
            apps = apps_resp.get("applications") or []
            if apps:
                app_sid = str(apps[0].get("sid") or "")
                if app_sid:
                    await _twilio_request(
                        "POST",
                        f"/Applications/{app_sid}.json",
                        cfg=cfg,
                        form_data={
                            "VoiceUrl": voice_url,
                            "VoiceMethod": "POST",
                            "StatusCallback": status_url,
                            "StatusCallbackMethod": "POST",
                        },
                    )
        if not app_sid:
            cr_sc, cr_resp = await _twilio_request(
                "POST",
                "/Applications.json",
                cfg=cfg,
                form_data={
                    "FriendlyName": "ScreenShare Call Forwarding",
                    "VoiceUrl": voice_url,
                    "VoiceMethod": "POST",
                    "StatusCallback": status_url,
                    "StatusCallbackMethod": "POST",
                },
            )
            if 200 <= cr_sc < 300 and cr_resp.get("sid"):
                app_sid = str(cr_resp["sid"])
            else:
                return cfg, str(cr_resp.get("message") or f"Failed to create TwiML App ({cr_sc})")

        if app_sid:
            cfg["twimlAppSid"] = app_sid
            updates["twimlAppSid"] = app_sid

    # 2. Ensure Twilio API Key (SK... + Secret) automatically if missing
    if not cfg.get("apiKeySid") or not cfg.get("apiKeySecret"):
        k_sc, k_resp = await _twilio_request(
            "POST",
            "/Keys.json",
            cfg=cfg,
            form_data={"FriendlyName": "ScreenShareVoiceSDKKey"},
        )
        if 200 <= k_sc < 300 and k_resp.get("sid") and k_resp.get("secret"):
            cfg["apiKeySid"] = str(k_resp["sid"])
            cfg["apiKeySecret"] = str(k_resp["secret"])
            updates["apiKeySid"] = cfg["apiKeySid"]
            updates["apiKeySecret"] = cfg["apiKeySecret"]

    if updates:
        await _update_twilio_settings_fields(updates)

    return cfg, None


async def ensure_master_twilio_identity(master_id: str) -> Dict[str, Any]:
    if not master_id:
        return {"success": False, "message": "Master ID is required"}

    admin_doc = await admins_collection.find_one({
        "$or": [
            {"_id": ObjectId(master_id) if ObjectId.is_valid(master_id) else None},
            {"phoneNumber": master_id},
        ]
    })
    if not admin_doc:
        return {"success": False, "message": "Master account not found"}

    raw_seed = re.sub(r"[^a-zA-Z0-9_]", "", str(admin_doc.get("_id") or master_id))
    identity = f"ssmaster_{raw_seed[:16]}"

    cfg, err = await ensure_twilio_infrastructure()
    token = ""
    status_msg = "Enter Twilio Account SID & Auth Token in Admin Panel -> Twilio Call Forwarding."

    if cfg["configured"] and cfg.get("apiKeySid") and cfg.get("apiKeySecret"):
        token = generate_twilio_voice_jwt(
            account_sid=cfg["accountSid"],
            api_key_sid=cfg["apiKeySid"],
            api_key_secret=cfg["apiKeySecret"],
            identity=identity,
            twiml_app_sid=cfg.get("twimlAppSid") or "",
            push_credential_sid=cfg.get("pushCredentialSid") or "",
        )
        if cfg.get("pushCredentialSid"):
            status_msg = f"Twilio Voice ready ({identity})"
        else:
            status_msg = f"Twilio token ready ({identity}) — add Push Credential SID (CR...) for FCM ringing"
    elif err:
        status_msg = err

    twilio_meta = {
        "identity": identity,
        "twimlAppSid": cfg.get("twimlAppSid") or "",
        "pushCredentialSid": cfg.get("pushCredentialSid") or "",
        "updatedAt": datetime.now(timezone.utc),
    }
    await admins_collection.update_one(
        {"_id": admin_doc["_id"]},
        {"$set": {"twilioVoice": twilio_meta, "updatedAt": datetime.now(timezone.utc)}},
    )

    return {
        "success": True,
        "configured": cfg["configured"],
        "hasToken": bool(token),
        "identity": identity,
        "token": token,
        "twimlAppSid": cfg.get("twimlAppSid") or "",
        "pushCredentialSid": cfg.get("pushCredentialSid") or "",
        "statusMessage": status_msg,
    }


async def provision_number_for_sim(
    device_code: str,
    sim_slot: int,
    subscription_id: int = -1,
    carrier_name: str = "SIM",
    sim_label: str = "",
    sim_phone_number: str = "",
    forwarding_mode: str = "all",
) -> Dict[str, Any]:
    code = device_code.strip().upper()
    if not code:
        return {"success": False, "message": "deviceConnectionCode is required"}

    cfg = await get_twilio_config()
    label = sim_label.strip() or f"SIM {sim_slot + 1}"
    mode = (forwarding_mode or cfg["defaultForwardingMode"] or "all").strip().lower()

    dev = await devices_collection.find_one({"deviceConnectionCode": code})
    master_id = str((dev or {}).get("masterId") or "")

    # 1. Existing assigned Twilio virtual number for this (device, simSlot)
    existing = await twilio_numbers_collection.find_one({
        "deviceConnectionCode": code,
        "simSlot": sim_slot,
    })
    if existing and existing.get("number"):
        num = format_e164(existing["number"])
        await twilio_numbers_collection.update_one(
            {"_id": existing["_id"]},
            {"$set": {
                "subscriptionId": subscription_id,
                "carrierName": carrier_name or existing.get("carrierName") or "SIM",
                "simLabel": label,
                "simPhoneNumber": sim_phone_number or existing.get("simPhoneNumber") or "",
                "masterId": master_id or existing.get("masterId") or "",
                "forwardingMode": mode,
                "ussdCode": build_ussd_code(num, mode=mode, action="enable"),
                "disableUssdCode": build_ussd_code(num, mode=mode, action="disable"),
                "updatedAt": datetime.now(timezone.utc),
            }},
        )
        master_identity = ""
        if master_id:
            res = await ensure_master_twilio_identity(master_id)
            master_identity = res.get("identity") or ""

        return {
            "success": True,
            "configured": cfg["configured"],
            "reused": True,
            "virtualNumber": num,
            "plivoNumber": num,
            "forwardUssdCode": build_ussd_code(num, mode=mode, action="enable"),
            "disableUssdCode": build_ussd_code(num, mode=mode, action="disable"),
            "simLabel": label,
            "simSlot": sim_slot,
            "masterConnected": bool(master_id),
            "masterIdentity": master_identity,
            "forwardingEnabled": bool(existing.get("forwardingEnabled", False)),
            "message": f"Assigned Twilio virtual number {num} for {label}",
        }

    # 2. Check pool of manually added / unassigned virtual numbers first
    pooled = await twilio_numbers_collection.find_one({"status": "available"})
    assigned_number = ""
    number_sid = ""
    source = "pool"

    if pooled and pooled.get("number"):
        assigned_number = format_e164(pooled["number"])
        number_sid = str(pooled.get("twilioSid") or "")
    elif cfg["configured"]:
        cfg, infra_err = await ensure_twilio_infrastructure(cfg)
        if infra_err:
            return {"success": False, "configured": True, "message": infra_err}

        voice_url = f"{cfg['publicBaseUrl']}/api/twilio/voice"
        status_url = f"{cfg['publicBaseUrl']}/api/twilio/status"

        # 2a. Reuse any unassigned owned Twilio IncomingPhoneNumber first
        owned_sc, owned_resp = await _twilio_request("GET", "/IncomingPhoneNumbers.json", cfg=cfg, params={"PageSize": 30})
        if 200 <= owned_sc < 300:
            for item in owned_resp.get("incoming_phone_numbers") or []:
                cand = format_e164(item.get("phone_number"))
                if not cand:
                    continue
                taken = await twilio_numbers_collection.find_one({"number": cand})
                if not taken or taken.get("status") == "available":
                    assigned_number = cand
                    number_sid = str(item.get("sid") or "")
                    source = "twilio_owned"
                    if number_sid:
                        await _twilio_request(
                            "POST",
                            f"/IncomingPhoneNumbers/{number_sid}.json",
                            cfg=cfg,
                            form_data={
                                "VoiceUrl": voice_url,
                                "VoiceMethod": "POST",
                                "StatusCallback": status_url,
                                "StatusCallbackMethod": "POST",
                            },
                        )
                    break

        # 2b. Search AvailablePhoneNumbers and purchase one
        if not assigned_number:
            country = cfg["countryIso"]
            candidates = []
            for num_path in (
                f"/AvailablePhoneNumbers/{country}/Local.json",
                f"/AvailablePhoneNumbers/{country}/Mobile.json",
                f"/AvailablePhoneNumbers/{country}/TollFree.json",
            ):
                sr_sc, sr_resp = await _twilio_request(
                    "GET",
                    num_path,
                    cfg=cfg,
                    params={"VoiceEnabled": "true", "PageSize": 5},
                )
                if 200 <= sr_sc < 300 and (sr_resp.get("available_phone_numbers") or []):
                    candidates = sr_resp["available_phone_numbers"]
                    break

            if not candidates:
                return {
                    "success": False,
                    "configured": True,
                    "message": (
                        f"No Twilio voice numbers available for country '{country}'. "
                        "Check Twilio balance/bundle or add an owned Twilio number in Admin Panel."
                    ),
                }

            cand_phone = str(candidates[0].get("phone_number") or "").strip()
            buy_sc, buy_resp = await _twilio_request(
                "POST",
                "/IncomingPhoneNumbers.json",
                cfg=cfg,
                form_data={
                    "PhoneNumber": cand_phone,
                    "VoiceUrl": voice_url,
                    "VoiceMethod": "POST",
                    "StatusCallback": status_url,
                    "StatusCallbackMethod": "POST",
                },
            )
            if not (200 <= buy_sc < 300):
                return {
                    "success": False,
                    "configured": True,
                    "message": str(
                        buy_resp.get("message")
                        or f"Twilio number purchase failed ({buy_sc}). Check account balance/regulatory bundle."
                    ),
                }
            assigned_number = format_e164(buy_resp.get("phone_number") or cand_phone)
            number_sid = str(buy_resp.get("sid") or "")
            source = "twilio_purchased"
    else:
        return {
            "success": False,
            "configured": False,
            "message": (
                "Twilio Account SID / Auth Token or Pool Number not configured yet. "
                "Add them in Admin Panel -> Twilio Call Forwarding."
            ),
        }

    ussd_enable = build_ussd_code(assigned_number, mode=mode, action="enable")
    ussd_disable = build_ussd_code(assigned_number, mode=mode, action="disable")
    doc = {
        "number": assigned_number,
        "twilioSid": number_sid,
        "deviceConnectionCode": code,
        "simSlot": sim_slot,
        "subscriptionId": subscription_id,
        "carrierName": carrier_name or "SIM",
        "simLabel": label,
        "simPhoneNumber": sim_phone_number or "",
        "masterId": master_id,
        "source": source,
        "status": "assigned",
        "forwardingMode": mode,
        "forwardingEnabled": False,
        "forwardingMethod": "",
        "forwardingLastStatus": "Twilio virtual number assigned. Ready to forward.",
        "ussdCode": ussd_enable,
        "disableUssdCode": ussd_disable,
        "updatedAt": datetime.now(timezone.utc),
    }

    await twilio_numbers_collection.update_one(
        {"number": assigned_number},
        {"$set": doc, "$setOnInsert": {"createdAt": datetime.now(timezone.utc)}},
        upsert=True,
    )

    master_identity = ""
    if master_id:
        res = await ensure_master_twilio_identity(master_id)
        master_identity = res.get("identity") or ""

    return {
        "success": True,
        "configured": cfg["configured"],
        "reused": False,
        "source": source,
        "virtualNumber": assigned_number,
        "plivoNumber": assigned_number,
        "forwardUssdCode": ussd_enable,
        "disableUssdCode": ussd_disable,
        "simLabel": label,
        "simSlot": sim_slot,
        "masterConnected": bool(master_id),
        "masterIdentity": master_identity,
        "forwardingEnabled": False,
        "message": f"Provisioned Twilio number {assigned_number} for {label}",
    }


async def find_mapping_by_twilio_number(raw_to: str) -> Optional[Dict[str, Any]]:
    digits = normalize_phone_digits(raw_to)
    if not digits:
        return None
    candidates = [f"+{digits}", digits]
    if len(digits) > 10:
        candidates.append(f"+91{digits[-10:]}")
        candidates.append(f"+1{digits[-10:]}")
        candidates.append(digits[-10:])
    doc = await twilio_numbers_collection.find_one({"number": {"$in": candidates}})
    if doc:
        return doc
    all_nums = await twilio_numbers_collection.find({"status": "assigned"}).to_list(500)
    tail = digits[-10:] if len(digits) >= 10 else digits
    for item in all_nums:
        item_digits = normalize_phone_digits(item.get("number"))
        if item_digits and item_digits.endswith(tail):
            return item
    return None


async def send_fcm_call_push(admin_doc: Dict[str, Any], payload_data: Dict[str, str], title: str, body: str) -> bool:
    token = str(admin_doc.get("fcmToken") or "").strip()
    if not token:
        return False

    try:
        import firebase_admin
        from firebase_admin import messaging

        if firebase_admin._apps:
            msg = messaging.Message(
                android=messaging.AndroidConfig(priority="high"),
                notification=messaging.Notification(title=title, body=body),
                data=payload_data,
                token=token,
            )
            messaging.send(msg)
            return True
    except Exception:
        pass

    sa_raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    sa_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if not sa_raw and not sa_path:
        return False
    try:
        from google.auth.transport.requests import Request as GoogleAuthRequest
        from google.oauth2 import service_account

        scopes = ["https://www.googleapis.com/auth/firebase.messaging"]
        if sa_raw.startswith("{"):
            creds = service_account.Credentials.from_service_account_info(json.loads(sa_raw), scopes=scopes)
        else:
            creds = service_account.Credentials.from_service_account_file(sa_path or sa_raw, scopes=scopes)
        creds.refresh(GoogleAuthRequest())
        fcm_url = f"https://fcm.googleapis.com/v1/projects/{creds.project_id}/messages:send"
        fcm_body = {"message": {"token": token, "android": {"priority": "HIGH"}, "data": payload_data}}
        headers = {"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json; UTF-8"}
        if httpx is not None:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(fcm_url, headers=headers, json=fcm_body)
                return 200 <= r.status_code < 300
    except Exception as e:
        print(f"⚠️ [Twilio FCM] Dispatch notice: {e}")
    return False


async def handle_twilio_voice_webhook(
    form_data: Dict[str, Any],
    signaling_manager: Any,
) -> str:
    call_sid = str(form_data.get("CallSid") or secrets.token_hex(12)).strip()
    from_num = str(form_data.get("From") or "Unknown").strip()
    to_num = str(form_data.get("To") or form_data.get("Called") or "").strip()
    direction = str(form_data.get("Direction") or "inbound").strip()

    cfg = await get_twilio_config()
    mapping = await find_mapping_by_twilio_number(to_num)
    if not mapping:
        await twilio_calls_collection.update_one(
            {"callSid": call_sid},
            {"$set": {
                "callSid": call_sid,
                "fromNumber": from_num,
                "toNumber": to_num,
                "status": "unmapped",
                "direction": direction,
                "createdAt": datetime.now(timezone.utc),
            }},
            upsert=True,
        )
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response><Say>This Twilio number is not assigned to an active device.</Say><Hangup/></Response>"
        )

    device_code = str(mapping.get("deviceConnectionCode") or "").upper()
    sim_label = str(mapping.get("simLabel") or f"SIM {int(mapping.get('simSlot', 0)) + 1}")
    carrier_name = str(mapping.get("carrierName") or "")

    dev = await devices_collection.find_one({"deviceConnectionCode": device_code})
    master_id = str((dev or {}).get("masterId") or mapping.get("masterId") or "").strip()
    device_name = str((dev or {}).get("deviceName") or device_code)

    if not master_id:
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response><Say>No master device is currently connected to receive this forwarded call.</Say><Hangup/></Response>"
        )

    master_res = await ensure_master_twilio_identity(master_id)
    master_identity = str(master_res.get("identity") or "").strip()
    if not master_identity:
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response><Say>Master voice identity is not ready.</Say><Hangup/></Response>"
        )

    admin_doc = await admins_collection.find_one({
        "$or": [
            {"_id": ObjectId(master_id) if ObjectId.is_valid(master_id) else None},
            {"phoneNumber": master_id},
        ]
    })

    formatted_to = format_e164(to_num)
    await twilio_calls_collection.update_one(
        {"callSid": call_sid},
        {"$set": {
            "callSid": call_sid,
            "fromNumber": from_num,
            "toNumber": formatted_to,
            "deviceConnectionCode": device_code,
            "deviceName": device_name,
            "simSlot": mapping.get("simSlot", 0),
            "simLabel": sim_label,
            "carrierName": carrier_name,
            "masterId": master_id,
            "masterIdentity": master_identity,
            "status": "ringing",
            "direction": direction,
            "updatedAt": datetime.now(timezone.utc),
        }, "$setOnInsert": {"createdAt": datetime.now(timezone.utc)}},
        upsert=True,
    )

    event_payload = {
        "callSid": call_sid,
        "roomCode": device_code,
        "deviceName": device_name,
        "callerNumber": from_num,
        "callerName": f"Forwarded • {sim_label}",
        "twilioNumber": formatted_to,
        "simLabel": sim_label,
        "carrierName": carrier_name,
        "masterIdentity": master_identity,
        "phase": "ringing",
        "type": "twilio_forwarded_call",
        "timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
    }

    if device_code and signaling_manager is not None:
        try:
            await signaling_manager.relay_message(device_code, "user", {
                "type": "twilio_incoming_call",
                "event": "twilio_incoming_call",
                "data": event_payload,
            })
        except Exception:
            pass

    if admin_doc:
        await send_fcm_call_push(
            admin_doc,
            payload_data={k: str(v) for k, v in event_payload.items()},
            title=f"Incoming on {sim_label} ({device_name})",
            body=f"Forwarded call from {from_num}",
        )

    status_cb = f"{cfg['publicBaseUrl']}/api/twilio/status"
    safe_caller_id = xml_escape(from_num)
    safe_identity = xml_escape(master_identity)
    safe_cb = xml_escape(status_cb)
    safe_code = xml_escape(device_code)
    safe_sim = xml_escape(sim_label)
    safe_to = xml_escape(formatted_to)

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        f'  <Dial callerId="{safe_caller_id}" timeout="45" action="{safe_cb}" method="POST">\n'
        "    <Client>\n"
        f"      <Identity>{safe_identity}</Identity>\n"
        f'      <Parameter name="roomCode" value="{safe_code}"/>\n'
        f'      <Parameter name="simLabel" value="{safe_sim}"/>\n'
        f'      <Parameter name="caller" value="{safe_caller_id}"/>\n'
        f'      <Parameter name="twilioNumber" value="{safe_to}"/>\n'
        "    </Client>\n"
        "  </Dial>\n"
        "</Response>"
    )


async def handle_twilio_status_webhook(
    form_data: Dict[str, Any],
    signaling_manager: Any,
) -> Dict[str, Any]:
    call_sid = str(form_data.get("CallSid") or form_data.get("DialCallSid") or "").strip()
    call_status = str(form_data.get("DialCallStatus") or form_data.get("CallStatus") or "completed").strip()
    duration = str(form_data.get("DialCallDuration") or form_data.get("CallDuration") or "0").strip()
    to_num = str(form_data.get("To") or "").strip()

    if call_sid:
        existing = await twilio_calls_collection.find_one({"callSid": call_sid})
        device_code = str((existing or {}).get("deviceConnectionCode") or "").upper()
        await twilio_calls_collection.update_one(
            {"callSid": call_sid},
            {"$set": {
                "status": call_status.lower(),
                "durationSeconds": int(duration) if duration.isdigit() else 0,
                "endedAt": datetime.now(timezone.utc),
                "updatedAt": datetime.now(timezone.utc),
            }},
            upsert=True,
        )
        if device_code and signaling_manager is not None:
            try:
                await signaling_manager.relay_message(device_code, "user", {
                    "type": "twilio_call_ended",
                    "event": "twilio_call_ended",
                    "data": {
                        "callSid": call_sid,
                        "roomCode": device_code,
                        "status": call_status,
                        "durationSeconds": int(duration) if duration.isdigit() else 0,
                        "toNumber": to_num,
                    },
                })
            except Exception:
                pass

    return {"success": True, "callSid": call_sid, "status": call_status}
