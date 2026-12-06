# [PLIVO COMMENTED OUT - SWITCHED TO TWILIO]
# import asyncio
# import base64
# import json
# import os
# import re
# import secrets
# import string
# import urllib.error
# import urllib.request
# from datetime import datetime, timezone
# from typing import Any, Dict, List, Optional, Tuple
# from xml.sax.saxutils import escape as xml_escape

# from bson import ObjectId

# from database import (
#     admins_collection,
#     devices_collection,
#     plivo_calls_collection,
#     plivo_numbers_collection,
#     settings_collection,
# )

# try:
#     import httpx
# except Exception:
#     httpx = None


# DEFAULT_PUBLIC_BASE_URL = os.getenv(
#     "PUBLIC_BASE_URL", "https://screensharing-fast-apis-1.onrender.com"
# ).rstrip("/")
# DEFAULT_SIP_DOMAIN = os.getenv("PLIVO_SIP_DOMAIN", "phone.plivo.com").strip() or "phone.plivo.com"


# def normalize_phone_digits(raw: Optional[str]) -> str:
#     if not raw:
#         return ""
#     s = str(raw).strip()
#     if s.lower().startswith("sip:"):
#         s = s[4:].split("@", 1)[0]
#     digits = re.sub(r"\D+", "", s)
#     return digits


# def format_e164(raw: Optional[str], default_country_code: str = "91") -> str:
#     digits = normalize_phone_digits(raw)
#     if not digits:
#         return ""
#     if str(raw or "").strip().startswith("+"):
#         return f"+{digits}"
#     if len(digits) == 10 and default_country_code:
#         return f"+{default_country_code}{digits}"
#     return f"+{digits}"


# def build_ussd_code(plivo_number: str, mode: str = "all", action: str = "enable") -> str:
#     clean_num = format_e164(plivo_number)
#     mode_norm = (mode or "all").strip().lower()
#     prefix_map = {
#         "all": "21",
#         "unconditional": "21",
#         "busy": "67",
#         "no_answer": "61",
#         "unanswered": "61",
#         "unreachable": "62",
#     }
#     code_num = prefix_map.get(mode_norm, "21")
#     if action == "disable":
#         return f"##{code_num}#"
#     return f"**{code_num}*{clean_num}#"


# async def get_plivo_config() -> Dict[str, Any]:
#     settings_doc = await settings_collection.find_one({"_id": "app_settings"}) or {}
#     db_cfg = settings_doc.get("plivo") if isinstance(settings_doc.get("plivo"), dict) else {}

#     auth_id = str(db_cfg.get("authId") or os.getenv("PLIVO_AUTH_ID") or "").strip()
#     auth_token = str(db_cfg.get("authToken") or os.getenv("PLIVO_AUTH_TOKEN") or "").strip()
#     app_id = str(db_cfg.get("appId") or os.getenv("PLIVO_APP_ID") or "").strip()
#     country_iso = str(db_cfg.get("countryIso") or os.getenv("PLIVO_COUNTRY_ISO") or "IN").strip().upper() or "IN"
#     number_type = str(db_cfg.get("numberType") or os.getenv("PLIVO_NUMBER_TYPE") or "local").strip().lower() or "local"
#     sip_domain = str(db_cfg.get("sipDomain") or DEFAULT_SIP_DOMAIN).strip() or "phone.plivo.com"
#     public_base_url = str(db_cfg.get("publicBaseUrl") or DEFAULT_PUBLIC_BASE_URL).strip().rstrip("/") or DEFAULT_PUBLIC_BASE_URL
#     forwarding_mode = str(db_cfg.get("defaultForwardingMode") or "all").strip().lower() or "all"

#     return {
#         "authId": auth_id,
#         "authToken": auth_token,
#         "appId": app_id,
#         "countryIso": country_iso,
#         "numberType": number_type,
#         "sipDomain": sip_domain,
#         "publicBaseUrl": public_base_url,
#         "defaultForwardingMode": forwarding_mode,
#         "configured": bool(auth_id and auth_token),
#     }


# async def _plivo_request(
#     method: str,
#     path: str,
#     cfg: Optional[Dict[str, Any]] = None,
#     payload: Optional[Dict[str, Any]] = None,
#     params: Optional[Dict[str, Any]] = None,
# ) -> Tuple[int, Dict[str, Any]]:
#     cfg = cfg or await get_plivo_config()
#     auth_id = cfg["authId"]
#     auth_token = cfg["authToken"]
#     if not auth_id or not auth_token:
#         return 400, {"error": "Plivo Auth ID and Auth Token are not configured."}

#     base = f"https://api.plivo.com/v1/Account/{auth_id}"
#     url = f"{base}{path}"

#     if httpx is not None:
#         try:
#             async with httpx.AsyncClient(timeout=20.0) as client:
#                 resp = await client.request(
#                     method=method.upper(),
#                     url=url,
#                     auth=(auth_id, auth_token),
#                     json=payload if payload is not None else None,
#                     params=params,
#                 )
#                 try:
#                     data = resp.json() if resp.text else {}
#                 except Exception:
#                     data = {"raw": resp.text}
#                 return resp.status_code, data if isinstance(data, dict) else {"data": data}
#         except Exception as e:
#             return 502, {"error": str(e)}

#     # Standard library fallback when httpx isn't installed
#     def _sync_call() -> Tuple[int, Dict[str, Any]]:
#         full_url = url
#         if params:
#             from urllib.parse import urlencode
#             full_url = f"{url}?{urlencode({k: v for k, v in params.items() if v is not None})}"
#         body = json.dumps(payload).encode("utf-8") if payload is not None else None
#         req = urllib.request.Request(full_url, data=body, method=method.upper())
#         token_b64 = base64.b64encode(f"{auth_id}:{auth_token}".encode("utf-8")).decode("ascii")
#         req.add_header("Authorization", f"Basic {token_b64}")
#         req.add_header("Content-Type", "application/json")
#         try:
#             with urllib.request.urlopen(req, timeout=20) as resp:
#                 raw = resp.read().decode("utf-8", errors="ignore")
#                 return resp.status, json.loads(raw) if raw else {}
#         except urllib.error.HTTPError as he:
#             raw = he.read().decode("utf-8", errors="ignore")
#             try:
#                 return he.code, json.loads(raw) if raw else {"error": str(he)}
#             except Exception:
#                 return he.code, {"error": raw or str(he)}
#         except Exception as exc:
#             return 502, {"error": str(exc)}

#     return await asyncio.to_thread(_sync_call)


# async def ensure_plivo_application(cfg: Optional[Dict[str, Any]] = None) -> Tuple[Optional[str], Optional[str]]:
#     cfg = cfg or await get_plivo_config()
#     if not cfg["configured"]:
#         return None, "Plivo credentials are not configured yet."

#     answer_url = f"{cfg['publicBaseUrl']}/api/plivo/answer"
#     hangup_url = f"{cfg['publicBaseUrl']}/api/plivo/status"

#     if cfg.get("appId"):
#         status_code, data = await _plivo_request(
#             "POST",
#             f"/Application/{cfg['appId']}/",
#             cfg=cfg,
#             payload={
#                 "answer_url": answer_url,
#                 "answer_method": "POST",
#                 "hangup_url": hangup_url,
#                 "hangup_method": "POST",
#             },
#         )
#         if 200 <= status_code < 300:
#             return cfg["appId"], None

#     # Check existing apps
#     status_code, apps_resp = await _plivo_request("GET", "/Application/", cfg=cfg, params={"limit": 20})
#     if 200 <= status_code < 300:
#         for app_obj in apps_resp.get("objects") or []:
#             if str(app_obj.get("app_name", "")).strip().lower() == "screenshare call forwarding":
#                 found_id = str(app_obj.get("app_id") or "")
#                 if found_id:
#                     await _plivo_request(
#                         "POST",
#                         f"/Application/{found_id}/",
#                         cfg=cfg,
#                         payload={
#                             "answer_url": answer_url,
#                             "answer_method": "POST",
#                             "hangup_url": hangup_url,
#                             "hangup_method": "POST",
#                         },
#                     )
#                     await _save_plivo_app_id(found_id)
#                     return found_id, None

#     # Create new Plivo Application
#     status_code, created = await _plivo_request(
#         "POST",
#         "/Application/",
#         cfg=cfg,
#         payload={
#             "app_name": "ScreenShare Call Forwarding",
#             "answer_url": answer_url,
#             "answer_method": "POST",
#             "hangup_url": hangup_url,
#             "hangup_method": "POST",
#             "default_app": False,
#         },
#     )
#     if 200 <= status_code < 300 and created.get("app_id"):
#         new_id = str(created["app_id"])
#         await _save_plivo_app_id(new_id)
#         return new_id, None

#     return None, str(created.get("error") or created.get("message") or f"Plivo Application create failed ({status_code})")


# async def _save_plivo_app_id(app_id: str):
#     settings_doc = await settings_collection.find_one({"_id": "app_settings"}) or {}
#     plivo_cfg = settings_doc.get("plivo") if isinstance(settings_doc.get("plivo"), dict) else {}
#     plivo_cfg["appId"] = app_id
#     await settings_collection.update_one(
#         {"_id": "app_settings"},
#         {"$set": {"plivo": plivo_cfg}},
#         upsert=True,
#     )


# async def ensure_master_sip_endpoint(master_id: str) -> Dict[str, Any]:
#     if not master_id:
#         return {"success": False, "message": "Master ID is required"}

#     admin_query = {
#         "$or": [
#             {"_id": ObjectId(master_id) if ObjectId.is_valid(master_id) else None},
#             {"phoneNumber": master_id},
#         ]
#     }
#     admin_doc = await admins_collection.find_one(admin_query)
#     if not admin_doc:
#         return {"success": False, "message": "Master account not found"}

#     cfg = await get_plivo_config()
#     existing_sip = admin_doc.get("plivoSip")
#     if isinstance(existing_sip, dict) and existing_sip.get("username") and existing_sip.get("password"):
#         return {
#             "success": True,
#             "configured": cfg["configured"],
#             "sip": existing_sip,
#         }

#     # Build deterministic clean SIP username (alphanumeric lowercase)
#     raw_seed = re.sub(r"[^a-z0-9]", "", str(admin_doc.get("_id") or master_id).lower())
#     username = f"ssmaster{raw_seed[:12]}"
#     alphabet = string.ascii_letters + string.digits
#     password = "Ss!" + "".join(secrets.choice(alphabet) for _ in range(14))
#     sip_domain = cfg["sipDomain"]
#     sip_uri = f"sip:{username}@{sip_domain}"

#     endpoint_id = ""
#     app_id = cfg.get("appId") or ""
#     plivo_registered = False
#     plivo_message = "Local SIP credentials generated (configure Plivo Auth ID & Token to activate cloud registration)."

#     if cfg["configured"]:
#         ensured_app_id, _ = await ensure_plivo_application(cfg)
#         if ensured_app_id:
#             app_id = ensured_app_id

#         # Check if endpoint username already exists in Plivo
#         sc, ep_list = await _plivo_request("GET", "/Endpoint/", cfg=cfg, params={"limit": 20})
#         matched_ep = None
#         if 200 <= sc < 300:
#             for ep in ep_list.get("objects") or []:
#                 if str(ep.get("username", "")).lower() == username.lower():
#                     matched_ep = ep
#                     break

#         if matched_ep:
#             endpoint_id = str(matched_ep.get("endpoint_id") or "")
#             # Update password and app_id to keep credentials synced
#             upd_sc, _ = await _plivo_request(
#                 "POST",
#                 f"/Endpoint/{endpoint_id}/",
#                 cfg=cfg,
#                 payload={"password": password, "alias": admin_doc.get("name") or username, "app_id": app_id},
#             )
#             plivo_registered = 200 <= upd_sc < 300
#             plivo_message = "Master Plivo SIP Endpoint synchronized." if plivo_registered else "Failed to sync existing Plivo SIP Endpoint."
#         else:
#             cr_sc, created = await _plivo_request(
#                 "POST",
#                 "/Endpoint/",
#                 cfg=cfg,
#                 payload={
#                     "username": username,
#                     "password": password,
#                     "alias": (admin_doc.get("name") or "Master Console")[:50],
#                     "app_id": app_id,
#                 },
#             )
#             if 200 <= cr_sc < 300:
#                 endpoint_id = str(created.get("endpoint_id") or "")
#                 plivo_registered = True
#                 plivo_message = "Plivo SIP Endpoint created & attached."
#             else:
#                 plivo_message = str(created.get("error") or created.get("message") or f"Plivo Endpoint error ({cr_sc})")

#     sip_doc = {
#         "username": username,
#         "password": password,
#         "domain": sip_domain,
#         "sipUri": sip_uri,
#         "endpointId": endpoint_id,
#         "appId": app_id,
#         "registered": plivo_registered,
#         "statusMessage": plivo_message,
#         "updatedAt": datetime.now(timezone.utc),
#     }
#     await admins_collection.update_one(
#         {"_id": admin_doc["_id"]},
#         {"$set": {"plivoSip": sip_doc, "updatedAt": datetime.now(timezone.utc)}},
#     )

#     return {
#         "success": True,
#         "configured": cfg["configured"],
#         "sip": sip_doc,
#     }


# async def provision_number_for_sim(
#     device_code: str,
#     sim_slot: int,
#     subscription_id: int = -1,
#     carrier_name: str = "SIM",
#     sim_label: str = "",
#     sim_phone_number: str = "",
#     forwarding_mode: str = "all",
# ) -> Dict[str, Any]:
#     code = device_code.strip().upper()
#     if not code:
#         return {"success": False, "message": "deviceConnectionCode is required"}

#     cfg = await get_plivo_config()
#     label = sim_label.strip() or f"SIM {sim_slot + 1}"
#     mode = (forwarding_mode or cfg["defaultForwardingMode"] or "all").strip().lower()

#     dev = await devices_collection.find_one({"deviceConnectionCode": code})
#     master_id = str((dev or {}).get("masterId") or "")

#     # 1. Check if this (device, simSlot) already has an assigned Plivo virtual number
#     existing = await plivo_numbers_collection.find_one({
#         "deviceConnectionCode": code,
#         "simSlot": sim_slot,
#     })
#     if existing and existing.get("number"):
#         num = format_e164(existing["number"])
#         await plivo_numbers_collection.update_one(
#             {"_id": existing["_id"]},
#             {"$set": {
#                 "subscriptionId": subscription_id,
#                 "carrierName": carrier_name or existing.get("carrierName") or "SIM",
#                 "simLabel": label,
#                 "simPhoneNumber": sim_phone_number or existing.get("simPhoneNumber") or "",
#                 "masterId": master_id or existing.get("masterId") or "",
#                 "forwardingMode": mode,
#                 "ussdCode": build_ussd_code(num, mode=mode, action="enable"),
#                 "disableUssdCode": build_ussd_code(num, mode=mode, action="disable"),
#                 "updatedAt": datetime.now(timezone.utc),
#             }},
#         )
#         master_sip = None
#         if master_id:
#             sip_res = await ensure_master_sip_endpoint(master_id)
#             master_sip = sip_res.get("sip")

#         return {
#             "success": True,
#             "configured": cfg["configured"],
#             "reused": True,
#             "plivoNumber": num,
#             "forwardUssdCode": build_ussd_code(num, mode=mode, action="enable"),
#             "disableUssdCode": build_ussd_code(num, mode=mode, action="disable"),
#             "simLabel": label,
#             "simSlot": sim_slot,
#             "masterConnected": bool(master_id),
#             "masterSipUri": (master_sip or {}).get("sipUri", ""),
#             "forwardingEnabled": bool(existing.get("forwardingEnabled", False)),
#             "message": f"Assigned Plivo virtual number {num} for {label}",
#         }

#     # 2. Look for an unassigned pooled virtual number first
#     pooled = await plivo_numbers_collection.find_one({"status": "available"})
#     assigned_number = ""
#     source = "pool"
#     app_id = cfg.get("appId") or ""

#     if pooled and pooled.get("number"):
#         assigned_number = format_e164(pooled["number"])
#     elif cfg["configured"]:
#         # Step S2: Search and buy an India/configured number via Plivo REST API & attach to Application
#         ensured_app_id, app_err = await ensure_plivo_application(cfg)
#         if not ensured_app_id:
#             return {
#                 "success": False,
#                 "configured": True,
#                 "message": app_err or "Failed to prepare Plivo Application.",
#             }
#         app_id = ensured_app_id

#         # First check numbers already owned in Plivo account that aren't assigned in DB yet
#         owned_sc, owned_resp = await _plivo_request("GET", "/Number/", cfg=cfg, params={"limit": 20})
#         if 200 <= owned_sc < 300:
#             for item in owned_resp.get("objects") or []:
#                 cand = format_e164(item.get("number"))
#                 if not cand:
#                     continue
#                 taken = await plivo_numbers_collection.find_one({"number": cand})
#                 if not taken or taken.get("status") == "available":
#                     assigned_number = cand
#                     source = "plivo_owned"
#                     # Attach to Plivo Application
#                     await _plivo_request(
#                         "POST",
#                         f"/Number/{cand.lstrip('+')}/",
#                         cfg=cfg,
#                         payload={"app_id": app_id},
#                     )
#                     break

#         # If no free owned number, search Plivo PhoneNumber inventory and buy
#         if not assigned_number:
#             search_params = {
#                 "country_iso": cfg["countryIso"],
#                 "services": "voice",
#                 "limit": 5,
#             }
#             if cfg.get("numberType"):
#                 search_params["type"] = cfg["numberType"]
#             sr_sc, sr_resp = await _plivo_request("GET", "/PhoneNumber/", cfg=cfg, params=search_params)
#             candidates = (sr_resp.get("objects") or []) if 200 <= sr_sc < 300 else []
#             if not candidates and "type" in search_params:
#                 search_params.pop("type", None)
#                 sr_sc, sr_resp = await _plivo_request("GET", "/PhoneNumber/", cfg=cfg, params=search_params)
#                 candidates = (sr_resp.get("objects") or []) if 200 <= sr_sc < 300 else []

#             if not candidates:
#                 return {
#                     "success": False,
#                     "configured": True,
#                     "message": (
#                         f"No Plivo voice numbers available for country '{cfg['countryIso']}'. "
#                         "Ensure India KYC is approved in Plivo or add a pre-rented Plivo number in Admin Panel."
#                     ),
#                 }

#             cand_raw = str(candidates[0].get("number") or "").strip()
#             buy_sc, buy_resp = await _plivo_request(
#                 "POST",
#                 f"/PhoneNumber/{cand_raw.lstrip('+')}/",
#                 cfg=cfg,
#                 payload={"app_id": app_id},
#             )
#             if not (200 <= buy_sc < 300):
#                 return {
#                     "success": False,
#                     "configured": True,
#                     "message": str(
#                         buy_resp.get("error")
#                         or buy_resp.get("message")
#                         or f"Plivo purchase failed ({buy_sc}). Check account balance & India KYC."
#                     ),
#                 }
#             assigned_number = format_e164(cand_raw)
#             source = "plivo_purchased"
#     else:
#         return {
#             "success": False,
#             "configured": False,
#             "message": (
#                 "Plivo Auth ID / Auth Token or Pool Number not configured yet. "
#                 "Add them in the Admin Panel -> Plivo Call Forwarding settings."
#             ),
#         }

#     # Step S3: Persist Plivo number <-> SIM label <-> User device <-> Master in MongoDB
#     ussd_enable = build_ussd_code(assigned_number, mode=mode, action="enable")
#     ussd_disable = build_ussd_code(assigned_number, mode=mode, action="disable")
#     doc = {
#         "number": assigned_number,
#         "deviceConnectionCode": code,
#         "simSlot": sim_slot,
#         "subscriptionId": subscription_id,
#         "carrierName": carrier_name or "SIM",
#         "simLabel": label,
#         "simPhoneNumber": sim_phone_number or "",
#         "masterId": master_id,
#         "appId": app_id,
#         "source": source,
#         "status": "assigned",
#         "forwardingMode": mode,
#         "forwardingEnabled": False,
#         "forwardingMethod": "",
#         "forwardingLastStatus": "Number provisioned. Ready to activate forwarding.",
#         "ussdCode": ussd_enable,
#         "disableUssdCode": ussd_disable,
#         "updatedAt": datetime.now(timezone.utc),
#     }

#     await plivo_numbers_collection.update_one(
#         {"number": assigned_number},
#         {"$set": doc, "$setOnInsert": {"createdAt": datetime.now(timezone.utc)}},
#         upsert=True,
#     )

#     master_sip = None
#     if master_id:
#         sip_res = await ensure_master_sip_endpoint(master_id)
#         master_sip = sip_res.get("sip")

#     return {
#         "success": True,
#         "configured": cfg["configured"],
#         "reused": False,
#         "source": source,
#         "plivoNumber": assigned_number,
#         "forwardUssdCode": ussd_enable,
#         "disableUssdCode": ussd_disable,
#         "simLabel": label,
#         "simSlot": sim_slot,
#         "masterConnected": bool(master_id),
#         "masterSipUri": (master_sip or {}).get("sipUri", ""),
#         "forwardingEnabled": False,
#         "message": f"Provisioned {assigned_number} for {label}",
#     }


# async def find_mapping_by_plivo_number(raw_to: str) -> Optional[Dict[str, Any]]:
#     digits = normalize_phone_digits(raw_to)
#     if not digits:
#         return None
#     candidates = [f"+{digits}", digits]
#     if len(digits) > 10:
#         candidates.append(f"+91{digits[-10:]}")
#         candidates.append(digits[-10:])
#     doc = await plivo_numbers_collection.find_one({"number": {"$in": candidates}})
#     if doc:
#         return doc
#     # Fallback suffix match across active assigned numbers
#     all_nums = await plivo_numbers_collection.find({"status": "assigned"}).to_list(500)
#     tail = digits[-10:] if len(digits) >= 10 else digits
#     for item in all_nums:
#         item_digits = normalize_phone_digits(item.get("number"))
#         if item_digits and item_digits.endswith(tail):
#             return item
#     return None


# async def send_fcm_call_push(admin_doc: Dict[str, Any], payload_data: Dict[str, str], title: str, body: str) -> bool:
#     token = str(admin_doc.get("fcmToken") or "").strip()
#     if not token:
#         return False

#     # Try firebase_admin first if initialized in deployment
#     try:
#         import firebase_admin
#         from firebase_admin import messaging

#         if firebase_admin._apps:
#             msg = messaging.Message(
#                 android=messaging.AndroidConfig(priority="high"),
#                 notification=messaging.Notification(title=title, body=body),
#                 data=payload_data,
#                 token=token,
#             )
#             messaging.send(msg)
#             return True
#     except Exception:
#         pass

#     # Fallback: direct FCM HTTP v1 using FIREBASE_SERVICE_ACCOUNT_JSON env/file if present
#     sa_raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
#     sa_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
#     if not sa_raw and not sa_path:
#         return False
#     try:
#         from google.auth.transport.requests import Request as GoogleAuthRequest
#         from google.oauth2 import service_account

#         scopes = ["https://www.googleapis.com/auth/firebase.messaging"]
#         if sa_raw.startswith("{"):
#             creds = service_account.Credentials.from_service_account_info(json.loads(sa_raw), scopes=scopes)
#         else:
#             creds = service_account.Credentials.from_service_account_file(sa_path or sa_raw, scopes=scopes)
#         creds.refresh(GoogleAuthRequest())
#         project_id = creds.project_id
#         fcm_url = f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
#         fcm_body = {
#             "message": {
#                 "token": token,
#                 "android": {"priority": "HIGH"},
#                 "data": payload_data,
#             }
#         }
#         headers = {
#             "Authorization": f"Bearer {creds.token}",
#             "Content-Type": "application/json; UTF-8",
#         }
#         if httpx is not None:
#             async with httpx.AsyncClient(timeout=8.0) as client:
#                 r = await client.post(fcm_url, headers=headers, json=fcm_body)
#                 return 200 <= r.status_code < 300
#     except Exception as e:
#         print(f"⚠️ [Plivo FCM] Dispatch notice: {e}")
#     return False


# async def handle_plivo_answer_webhook(
#     form_data: Dict[str, Any],
#     signaling_manager: Any,
# ) -> str:
#     """
#     Steps 3-6 from architecture diagram:
#     - Plivo requests POST /api/plivo/answer (To, From, CallUUID)
#     - Maps To Plivo number -> SIM label + User device + connected Master
#     - Ensures Master SIP endpoint & dispatches high-priority WebSocket + FCM wake notification
#     - Returns Plivo XML <Response><Dial><User>sip:...</User></Dial></Response>
#     """
#     call_uuid = str(form_data.get("CallUUID") or form_data.get("call_uuid") or uuid_fallback())
#     from_num = str(form_data.get("From") or form_data.get("from") or "Unknown").strip()
#     to_num = str(form_data.get("To") or form_data.get("to") or "").strip()
#     direction = str(form_data.get("Direction") or "inbound").strip()

#     cfg = await get_plivo_config()
#     mapping = await find_mapping_by_plivo_number(to_num)
#     if not mapping:
#         await plivo_calls_collection.update_one(
#             {"callUuid": call_uuid},
#             {"$set": {
#                 "callUuid": call_uuid,
#                 "fromNumber": from_num,
#                 "toNumber": to_num,
#                 "status": "unmapped",
#                 "direction": direction,
#                 "createdAt": datetime.now(timezone.utc),
#             }},
#             upsert=True,
#         )
#         return (
#             '<?xml version="1.0" encoding="UTF-8"?>'
#             "<Response><Speak>This virtual number is not assigned to any active device.</Speak><Hangup/></Response>"
#         )

#     device_code = str(mapping.get("deviceConnectionCode") or "").upper()
#     sim_label = str(mapping.get("simLabel") or f"SIM {int(mapping.get('simSlot', 0)) + 1}")
#     carrier_name = str(mapping.get("carrierName") or "")

#     dev = await devices_collection.find_one({"deviceConnectionCode": device_code})
#     master_id = str((dev or {}).get("masterId") or mapping.get("masterId") or "").strip()
#     device_name = str((dev or {}).get("deviceName") or device_code)

#     if not master_id:
#         return (
#             '<?xml version="1.0" encoding="UTF-8"?>'
#             "<Response><Speak>No master device is currently connected to receive this forwarded call.</Speak><Hangup/></Response>"
#         )

#     sip_res = await ensure_master_sip_endpoint(master_id)
#     sip_info = sip_res.get("sip") or {}
#     sip_uri = str(sip_info.get("sipUri") or "").strip()
#     if not sip_uri:
#         return (
#             '<?xml version="1.0" encoding="UTF-8"?>'
#             "<Response><Speak>Master SIP endpoint is not ready.</Speak><Hangup/></Response>"
#         )

#     admin_doc = await admins_collection.find_one({
#         "$or": [
#             {"_id": ObjectId(master_id) if ObjectId.is_valid(master_id) else None},
#             {"phoneNumber": master_id},
#         ]
#     })

#     # Log call in MongoDB
#     await plivo_calls_collection.update_one(
#         {"callUuid": call_uuid},
#         {"$set": {
#             "callUuid": call_uuid,
#             "fromNumber": from_num,
#             "toNumber": format_e164(to_num),
#             "deviceConnectionCode": device_code,
#             "deviceName": device_name,
#             "simSlot": mapping.get("simSlot", 0),
#             "simLabel": sim_label,
#             "carrierName": carrier_name,
#             "masterId": master_id,
#             "masterSipUri": sip_uri,
#             "status": "ringing",
#             "direction": direction,
#             "updatedAt": datetime.now(timezone.utc),
#         }, "$setOnInsert": {"createdAt": datetime.now(timezone.utc)}},
#         upsert=True,
#     )

#     event_payload = {
#         "callUuid": call_uuid,
#         "roomCode": device_code,
#         "deviceName": device_name,
#         "callerNumber": from_num,
#         "callerName": f"Forwarded • {sim_label}",
#         "plivoNumber": format_e164(to_num),
#         "simLabel": sim_label,
#         "carrierName": carrier_name,
#         "masterSipUri": sip_uri,
#         "phase": "ringing",
#         "type": "plivo_forwarded_call",
#         "timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
#     }

#     # Step 5a: Notify live Master via WebSocket room immediately
#     if device_code and signaling_manager is not None:
#         try:
#             await signaling_manager.relay_message(device_code, "user", {
#                 "type": "plivo_incoming_call",
#                 "event": "plivo_incoming_call",
#                 "data": event_payload,
#             })
#         except Exception:
#             pass

#     # Step 5b: High-priority FCM wake push (if Firebase credentials available on server)
#     if admin_doc:
#         await send_fcm_call_push(
#             admin_doc,
#             payload_data={k: str(v) for k, v in event_payload.items()},
#             title=f"Incoming on {sim_label} ({device_name})",
#             body=f"Forwarded call from {from_num}",
#         )

#     status_cb = f"{cfg['publicBaseUrl']}/api/plivo/status"
#     safe_headers = xml_escape(
#         f"X-User-Code={device_code},X-Sim-Label={sim_label},X-Caller={from_num},X-Plivo-Number={format_e164(to_num)}"
#     )
#     safe_caller_id = xml_escape(from_num)
#     safe_sip = xml_escape(sip_uri)
#     safe_cb = xml_escape(status_cb)

#     return (
#         '<?xml version="1.0" encoding="UTF-8"?>\n'
#         "<Response>\n"
#         f'  <Dial callerId="{safe_caller_id}" timeout="45" callbackUrl="{safe_cb}" callbackMethod="POST">\n'
#         f'    <User sipHeaders="{safe_headers}">{safe_sip}</User>\n'
#         "  </Dial>\n"
#         "</Response>"
#     )


# async def handle_plivo_status_webhook(
#     form_data: Dict[str, Any],
#     signaling_manager: Any,
# ) -> Dict[str, Any]:
#     call_uuid = str(form_data.get("CallUUID") or form_data.get("DialALegUUID") or "").strip()
#     call_status = str(form_data.get("CallStatus") or form_data.get("DialAction") or "completed").strip()
#     hangup_cause = str(form_data.get("HangupCause") or form_data.get("DialHangupCause") or "").strip()
#     duration = str(form_data.get("Duration") or form_data.get("BillDuration") or "0").strip()
#     total_cost = str(form_data.get("TotalCost") or "0").strip()
#     to_num = str(form_data.get("To") or "").strip()

#     if call_uuid:
#         existing = await plivo_calls_collection.find_one({"callUuid": call_uuid})
#         device_code = str((existing or {}).get("deviceConnectionCode") or "").upper()
#         await plivo_calls_collection.update_one(
#             {"callUuid": call_uuid},
#             {"$set": {
#                 "status": call_status.lower(),
#                 "hangupCause": hangup_cause,
#                 "durationSeconds": int(duration) if duration.isdigit() else 0,
#                 "totalCost": total_cost,
#                 "endedAt": datetime.now(timezone.utc),
#                 "updatedAt": datetime.now(timezone.utc),
#             }},
#             upsert=True,
#         )
#         if device_code and signaling_manager is not None:
#             try:
#                 await signaling_manager.relay_message(device_code, "user", {
#                     "type": "plivo_call_ended",
#                     "event": "plivo_call_ended",
#                     "data": {
#                         "callUuid": call_uuid,
#                         "roomCode": device_code,
#                         "status": call_status,
#                         "hangupCause": hangup_cause,
#                         "durationSeconds": int(duration) if duration.isdigit() else 0,
#                         "toNumber": to_num,
#                     },
#                 })
#             except Exception:
#                 pass

#     return {"success": True, "callUuid": call_uuid, "status": call_status}


# def uuid_fallback() -> str:
#     return secrets.token_hex(12)
