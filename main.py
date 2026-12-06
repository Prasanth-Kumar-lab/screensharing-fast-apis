import os
import uuid
import random
import string
from datetime import datetime, timezone
from bson import ObjectId
from fastapi import FastAPI, Depends, HTTPException, status, WebSocket, WebSocketDisconnect, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.middleware.cors import CORSMiddleware
import json

from config import MONGO_URI, DATABASE_NAME, SERVER_HOST, SERVER_PORT
from database import (
    init_db_indexes,
    users_collection,
    admins_collection,
    devices_collection,
    otps_collection,
    support_collection,
    settings_collection,
    plans_collection,
    notifications_collection,
    # [PLIVO COMMENTED OUT - SWITCHED TO TWILIO]
    # plivo_numbers_collection,
    # plivo_calls_collection,
    twilio_numbers_collection,
    twilio_calls_collection,
)
# from plivo_service import (
#     build_ussd_code,
#     ensure_master_sip_endpoint,
#     ensure_plivo_application,
#     format_e164,
#     get_plivo_config,
#     handle_plivo_answer_webhook,
#     handle_plivo_status_webhook,
#     provision_number_for_sim,
# )
from twilio_service import (
    build_ussd_code,
    ensure_master_twilio_identity,
    ensure_twilio_infrastructure,
    format_e164,
    get_twilio_config,
    handle_twilio_status_webhook,
    handle_twilio_voice_webhook,
    provision_number_for_sim,
)
from auth import create_access_token, get_current_user
from schemas import (
    SendOtpRequest,
    VerifyOtpRequest,
    MasterRegisterRequest,
    UserRegisterRequest,
    CheckCodeRequest,
    ConnectDeviceRequest,
    UpdateDeviceRequest,
    SupportTicketRequest,
    NotificationEventRequest,
    DeviceStatusUpdateRequest,
)
from signaling import signaling_manager
from transliterator import to_romanized, detect_indic_script
from speech_transcriber import transcribe_audio_bytes
from admin_dashboard import get_admin_html

app = FastAPI(
    title="Screen Sharing & Remote Control Fast APIs",
    description="Custom FastAPI backend with MongoDB Compass integration replacing Firebase Realtime Database and standard OTP verification.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def generate_random_otp(length: int = 6) -> str:
    return "".join(random.choices(string.digits, k=length))

def generate_device_code(length: int = 6) -> str:
    chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(random.choices(chars, k=length))

def serialize_doc(doc: dict) -> dict:
    if not doc:
        return {}
    res = {}
    for k, v in doc.items():
        if isinstance(v, ObjectId):
            res[k] = str(v)
        elif isinstance(v, datetime):
            res[k] = v.isoformat()
        elif isinstance(v, dict):
            res[k] = serialize_doc(v)
        elif isinstance(v, list):
            res[k] = [serialize_doc(i) if isinstance(i, dict) else (str(i) if isinstance(i, ObjectId) else i) for i in v]
        else:
            res[k] = v
    if "_id" in res and "id" not in res:
        res["id"] = res["_id"]
    return res

@app.on_event("startup")
async def on_startup():
    await init_db_indexes()

@app.get("/", summary="Root health check")
@app.get("/health", summary="Health check endpoint for Render and uptime monitors")
async def health_check():
    return {
        "status": "healthy",
        "service": "Screen Sharing Fast APIs",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

# ==============================================================================
# SUPER ADMIN COMMAND CENTER (PREMIUM WEB ADMIN PANEL)
# ==============================================================================

@app.get("/admin", response_class=HTMLResponse, summary="Super Admin Command Center UI")
@app.get("/dashboard", response_class=HTMLResponse, summary="Super Admin Command Center UI")
async def serve_admin_panel():
    return HTMLResponse(content=get_admin_html(), status_code=200)

@app.get("/api/admin/panel/overview", summary="Admin Panel aggregated metrics")
async def get_admin_panel_overview():
    try:
        all_devs = await devices_collection.find({}).to_list(1000)
        total_devs = len(all_devs)
        
        online_count = 0
        charging_count = 0
        active_calls_count = 0
        bat_high = 0
        bat_mid = 0
        bat_low = 0

        for d in all_devs:
            code = d.get("deviceConnectionCode")
            is_active_room = code in signaling_manager.active_rooms
            is_online = is_active_room or d.get("isOnline") is True
            if is_online:
                online_count += 1
            if d.get("isCharging") or d.get("isPlugged"):
                charging_count += 1
            if d.get("activeCall"):
                active_calls_count += 1
            
            b_lvl = d.get("batteryLevel", 100)
            if b_lvl > 70:
                bat_high += 1
            elif b_lvl >= 30:
                bat_mid += 1
            else:
                bat_low += 1

        total_users = len(await users_collection.find({}).to_list(1000))
        total_masters = len(await admins_collection.find({}).to_list(1000))
        total_notifs = len(await notifications_collection.find({}).to_list(2000))

        return {
            "success": True,
            "stats": {
                "totalDevices": total_devs,
                "onlineDevices": online_count,
                "chargingDevices": charging_count,
                "totalUsers": total_users,
                "totalMasters": total_masters,
                "activeCalls": active_calls_count,
                "totalNotifications": total_notifs,
                "activeRooms": len(signaling_manager.active_rooms),
                "batteryDistribution": {
                    "high": bat_high,
                    "medium": bat_mid,
                    "low": bat_low,
                    "charging": charging_count
                }
            },
            "server": {
                "status": "online",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "activeRooms": list(signaling_manager.active_rooms.keys())
            }
        }
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.get("/api/admin/panel/devices", summary="Admin Panel devices list")
async def get_admin_panel_devices():
    try:
        devs = await devices_collection.find({}).to_list(1000)
        res = []
        for d in devs:
            code = d.get("deviceConnectionCode")
            is_online = code in signaling_manager.active_rooms or d.get("isOnline") is True
            doc = serialize_doc(d)
            doc["isOnline"] = is_online
            res.append(doc)
        return {"success": True, "devices": res}
    except Exception as e:
        return {"success": False, "devices": [], "message": str(e)}

@app.get("/api/admin/panel/users", summary="Admin Panel users and masters list")
async def get_admin_panel_users():
    try:
        users = await users_collection.find({}).to_list(1000)
        masters = await admins_collection.find({}).to_list(1000)
        return {
            "success": True,
            "users": [serialize_doc(u) for u in users],
            "masters": [serialize_doc(m) for m in masters]
        }
    except Exception as e:
        return {"success": False, "users": [], "masters": [], "message": str(e)}

@app.get("/api/admin/panel/notifications", summary="Admin Panel recent notifications feed")
async def get_admin_panel_notifications():
    try:
        docs = await notifications_collection.find({}).sort("createdAt", -1).to_list(100)
        return {"success": True, "notifications": [serialize_doc(d) for d in docs]}
    except Exception as e:
        return {"success": False, "notifications": [], "message": str(e)}

@app.post("/api/admin/panel/kick", summary="Force invalidate active session / kick device")
async def kick_device_session(req: dict):
    try:
        phone = req.get("phoneNumber")
        code = req.get("deviceConnectionCode")
        role = req.get("role", "user")
        new_session = str(uuid.uuid4())

        if role == "master":
            await admins_collection.update_many(
                {"$or": [{"phoneNumber": phone}, {"_id": ObjectId(phone) if ObjectId.is_valid(phone) else None}]},
                {"$set": {"currentSessionId": new_session, "updatedAt": datetime.now(timezone.utc)}}
            )
        else:
            query = []
            if phone:
                query.append({"phoneNumber": phone})
            if code:
                query.append({"deviceConnectionCode": code})
            if query:
                await users_collection.update_many(
                    {"$or": query},
                    {"$set": {"currentSessionId": new_session, "updatedAt": datetime.now(timezone.utc)}}
                )

        if code and code in signaling_manager.active_rooms:
            room = signaling_manager.active_rooms[code]
            ws = room.get(role)
            if ws:
                try:
                    await ws.send_json({"type": "session_replaced", "message": "Session invalidated by Administrator"})
                    await ws.close(code=4001, reason="ADMIN_KICK")
                except Exception:
                    pass

        return {"success": True, "message": f"Session for {code or phone} invalidated. Device forced to logout."}
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.post("/api/admin/panel/settings", summary="Update global app settings from admin panel")
async def update_admin_panel_settings(req: dict):
    try:
        doc = {
            "appLinks": {
                "title": req.get("title", "Screen Sharing System"),
                "subTitle": req.get("subTitle", "Connect & Share effortlessly"),
                "applink": req.get("applink", "https://example.com/download"),
                "buttonText": "Download Now"
            },
            "termsAndCondition": req.get("terms", ""),
            "privacyPolicy": req.get("privacy", ""),
            "updatedAt": datetime.now(timezone.utc)
        }
        await settings_collection.update_one(
            {"_id": "app_settings"},
            {"$set": doc},
            upsert=True
        )
        return {"success": True, "message": "Settings updated successfully"}
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.delete("/api/admin/panel/device/{code}", summary="Delete device from admin panel")
async def delete_admin_panel_device(code: str):
    try:
        clean_code = code.strip().upper()
        await devices_collection.delete_one({"deviceConnectionCode": clean_code})
        if clean_code in signaling_manager.active_rooms:
            try:
                for r, ws in list(signaling_manager.active_rooms[clean_code].items()):
                    await ws.close(code=1000)
                del signaling_manager.active_rooms[clean_code]
            except Exception:
                pass
        return {"success": True, "message": f"Device {clean_code} deleted"}
    except Exception as e:
        return {"success": False, "message": str(e)}

# ==============================================================================
# 1. AUTHENTICATION & DYNAMIC OTP (Sent in response for UI Snackbar)
# ==============================================================================

@app.post("/api/auth/send-otp", summary="Generate dynamic OTP and return in response for snackbar display")
async def send_otp(req: SendOtpRequest):
    phone = req.phoneNumber.strip()
    otp_code = generate_random_otp(6)
    
    # Store dynamic OTP in MongoDB
    await otps_collection.update_one(
        {"phoneNumber": phone},
        {"$set": {
            "phoneNumber": phone,
            "otp": otp_code,
            "role": req.role,
            "createdAt": datetime.now(timezone.utc)
        }},
        upsert=True
    )
    
    return {
        "success": True,
        "message": f"OTP sent successfully. Enter OTP: {otp_code}",
        "otp": otp_code,  # Displayed in UI snackbar
        "phoneNumber": phone
    }

@app.post("/api/auth/verify-otp", summary="Verify OTP and return access token without restrictions")
async def verify_otp(req: VerifyOtpRequest):
    phone = req.phoneNumber.strip()
    stored = await otps_collection.find_one({"phoneNumber": phone})
    
    if not stored or stored.get("otp") != req.otp.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP code"
        )
    
    role = req.role or stored.get("role", "user")
    
    # Check if already registered
    if role == "master":
        account = await admins_collection.find_one({"phoneNumber": phone})
    else:
        account = await users_collection.find_one({"phoneNumber": phone})
        
    is_registered = account is not None
    user_id = str(account["_id"]) if account else phone
    
    # Enforce Single Device Login: Generate unique session token for this device
    new_session_id = str(uuid.uuid4())
    device_id = req.deviceId or ""
    device_name = req.deviceName or ("Master Console" if role == "master" else "Mobile User")

    token = create_access_token({
        "sub": user_id,
        "phoneNumber": phone,
        "role": role,
        "sessionId": new_session_id,
        "deviceId": device_id,
    })
    
    # Store active session on user/admin document to immediately invalidate all other devices
    col = admins_collection if role == "master" else users_collection
    update_data = {
        "lastLogin": datetime.now(timezone.utc),
        "isOnline": True,
        "currentSessionId": new_session_id,
        "currentDeviceId": device_id,
        "lastLoginDeviceName": device_name,
    }
    if req.fcmToken:
        update_data["fcmToken"] = req.fcmToken

    if account:
        await col.update_one({"_id": account["_id"]}, {"$set": update_data})
    else:
        # Pre-seed document for new user
        await col.update_one(
            {"phoneNumber": phone},
            {"$set": update_data},
            upsert=True
        )

    return {
        "success": True,
        "message": "OTP verified successfully",
        "accessToken": token,
        "token": token,
        "isRegistered": is_registered,
        "role": role
    }

# ==============================================================================
# 2. COMPLETE REGISTRATION (No strict check / fully unlocked)
# ==============================================================================

@app.post("/api/admin/complete-registration", summary="Register master admin profile")
async def register_master(req: MasterRegisterRequest, current=Depends(get_current_user)):
    phone = req.phoneNumber.strip()
    existing = await admins_collection.find_one({"phoneNumber": phone})
    
    doc = {
        "phoneNumber": phone,
        "name": req.name,
        "email": req.email,
        "role": "master",
        "termsAccepted": req.termsAccepted,
        "permissions": req.permissions,
        "location": req.location,
        "fcmToken": req.fcmToken,
        "isRegistered": True,
        "isVerified": True,
        "planStatus": "active",
        "maxDevicesAllowed": 999,
        "updatedAt": datetime.now(timezone.utc),
    }
    
    if existing:
        await admins_collection.update_one({"_id": existing["_id"]}, {"$set": doc})
        master_id = str(existing["_id"])
    else:
        doc["createdAt"] = datetime.now(timezone.utc)
        res = await admins_collection.insert_one(doc)
        master_id = str(res.inserted_id)

    session_id = current.get("sessionId") or str(uuid.uuid4())
    token = create_access_token({
        "sub": master_id,
        "phoneNumber": phone,
        "role": "master",
        "sessionId": session_id,
        "deviceId": current.get("deviceId", ""),
    })
    return {
        "success": True,
        "message": "Master profile registered successfully",
        "token": token,
        "accessToken": token,
        "masterId": master_id
    }

@app.post("/api/auth/complete-registration", summary="Register user client device profile")
async def register_user(req: UserRegisterRequest, current=Depends(get_current_user)):
    phone = req.phoneNumber.strip()
    existing = await users_collection.find_one({"phoneNumber": phone})
    
    # Generate unique device code if not already assigned
    device_code = existing.get("deviceConnectionCode") if existing else None
    if not device_code:
        while True:
            candidate = generate_device_code(6)
            if not await devices_collection.find_one({"deviceConnectionCode": candidate}):
                device_code = candidate
                break

    doc = {
        "phoneNumber": phone,
        "name": req.name,
        "email": req.email,
        "role": "user",
        "deviceName": req.deviceName,
        "deviceType": req.deviceType,
        "deviceConnectionCode": device_code,
        "termsAccepted": req.termsAccepted,
        "permissions": req.permissions,
        "location": req.location,
        "signatureImage": req.signatureUrl,
        "videoAuth": req.videoAuthUrl,
        "fcmToken": req.fcmToken,
        "isRegistered": True,
        "isVerified": True,
        "isOnline": True,
        "updatedAt": datetime.now(timezone.utc),
    }
    
    if existing:
        await users_collection.update_one({"_id": existing["_id"]}, {"$set": doc})
        user_id = str(existing["_id"])
    else:
        doc["createdAt"] = datetime.now(timezone.utc)
        res = await users_collection.insert_one(doc)
        user_id = str(res.inserted_id)

    # Sync device code collection
    await devices_collection.update_one(
        {"deviceConnectionCode": device_code},
        {"$set": {
            "deviceConnectionCode": device_code,
            "userId": user_id,
            "phoneNumber": phone,
            "deviceName": req.deviceName,
            "deviceType": req.deviceType,
            "isOnline": True,
            "updatedAt": datetime.now(timezone.utc)
        }},
        upsert=True
    )

    session_id = current.get("sessionId") or str(uuid.uuid4())
    token = create_access_token({
        "sub": user_id,
        "phoneNumber": phone,
        "role": "user",
        "sessionId": session_id,
        "deviceId": current.get("deviceId", ""),
    })
    return {
        "success": True,
        "message": "User registered successfully",
        "token": token,
        "accessToken": token,
        "deviceConnectionCode": device_code,
        "userId": user_id
    }

# ==============================================================================
# 3. PROFILES & SETTINGS
# ==============================================================================

@app.get("/api/admin/profile", summary="Fetch master profile and registered devices")
async def get_master_profile(current=Depends(get_current_user)):
    user_id = current.get("sub")
    phone = current.get("phoneNumber")
    
    admin = await admins_collection.find_one({"$or": [{"_id": ObjectId(user_id) if ObjectId.is_valid(user_id) else None}, {"phoneNumber": phone}]})
    if not admin:
        admin = {
            "_id": ObjectId(user_id) if ObjectId.is_valid(user_id) else ObjectId(),
            "phoneNumber": phone or "",
            "name": "Master Admin",
            "email": "",
            "role": "master",
            "isRegistered": True,
            "isVerified": True,
            "planStatus": "active",
            "maxDevicesAllowed": 999,
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
        }
        await admins_collection.insert_one(admin)
        
    admin_data = serialize_doc(admin)
    admin_data["maxDevicesAllowed"] = 999
    admin_data["deviceLimitReached"] = False
    admin_data["planStatus"] = "active"
    
    # Fetch paired devices
    paired_docs = await devices_collection.find({"masterId": user_id}).to_list(100)
    admin_data["devices"] = [d.get("deviceConnectionCode") for d in paired_docs]
    admin_data["registeredDevices"] = admin_data["devices"]

    settings_doc = await settings_collection.find_one({"_id": "app_settings"})
    
    return {
        "success": True,
        "message": "Profile fetched successfully",
        "masterProfile": admin_data,
        "settings": serialize_doc(settings_doc)
    }

@app.get("/api/auth/profile", summary="Fetch user client device profile")
async def get_user_profile(current=Depends(get_current_user)):
    user_id = current.get("sub")
    phone = current.get("phoneNumber")
    
    user_doc = await users_collection.find_one({"$or": [{"_id": ObjectId(user_id) if ObjectId.is_valid(user_id) else None}, {"phoneNumber": phone}]})
    if not user_doc:
        device_code = generate_device_code(6)
        user_doc = {
            "_id": ObjectId(user_id) if ObjectId.is_valid(user_id) else ObjectId(),
            "phoneNumber": phone or "",
            "name": "User Device",
            "email": "",
            "role": "user",
            "deviceName": "Android Device",
            "deviceType": "Mobile",
            "deviceConnectionCode": device_code,
            "isRegistered": True,
            "isVerified": True,
            "isOnline": True,
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
        }
        await users_collection.insert_one(user_doc)
        await devices_collection.update_one(
            {"deviceConnectionCode": device_code},
            {"$set": {
                "deviceConnectionCode": device_code,
                "userId": str(user_doc["_id"]),
                "phoneNumber": phone or "",
                "deviceName": "Android Device",
                "deviceType": "Mobile",
                "isOnline": True,
                "updatedAt": datetime.now(timezone.utc),
            }},
            upsert=True,
        )
        
    settings_doc = await settings_collection.find_one({"_id": "app_settings"})
    return {
        "success": True,
        "message": "Profile fetched successfully",
        "userProfile": serialize_doc(user_doc),
        "settings": serialize_doc(settings_doc)
    }

@app.post("/api/admin/getapplinks")
@app.get("/api/admin/getapplinks")
async def get_app_links():
    settings_doc = await settings_collection.find_one({"_id": "app_settings"})
    return serialize_doc(settings_doc.get("appLinks", {})) if settings_doc else {}

@app.get("/api/settings/terms")
async def get_terms():
    settings_doc = await settings_collection.find_one({"_id": "app_settings"})
    return {"terms": settings_doc.get("termsAndCondition", "") if settings_doc else ""}

# ==============================================================================
# 4. DIRECT DEVICE PAIRING & CONNECTION (Without verified/purchased barriers)
# ==============================================================================

@app.post("/api/admin/check-code", summary="Check device code availability")
async def check_code(req: CheckCodeRequest, current=Depends(get_current_user)):
    code = req.code.strip().toUpperCase() if hasattr(req.code, "toUpperCase") else req.code.strip().upper()
    dev = await devices_collection.find_one({"deviceConnectionCode": code})
    
    if not dev and len(code) >= 4:
        dev = {
            "deviceConnectionCode": code,
            "deviceName": "User Device",
            "deviceType": "Mobile",
            "isOnline": code in signaling_manager.active_rooms,
        }
        await devices_collection.update_one(
            {"deviceConnectionCode": code},
            {"$set": dev},
            upsert=True,
        )
    elif not dev:
        return {"isVaildCode": "No", "connected": False, "thisMaster": False}
        
    master_id = dev.get("masterId")
    current_master_id = current.get("sub")
    
    connected = bool(master_id)
    this_master = (master_id == current_master_id)
    
    return {
        "isVaildCode": "Yes",
        "connected": connected,
        "thisMaster": this_master,
        "deviceName": dev.get("deviceName", "Device"),
        "deviceType": dev.get("deviceType", "Mobile")
    }

@app.post("/api/admin/connect-device", summary="Connect master to user device directly")
async def connect_device(req: ConnectDeviceRequest, current=Depends(get_current_user)):
    code = req.code.strip().upper()
    master_id = current.get("sub")
        
    await devices_collection.update_one(
        {"deviceConnectionCode": code},
        {"$set": {
            "deviceConnectionCode": code,
            "masterId": master_id,
            "connectedAt": datetime.now(timezone.utc),
            "isOnline": True
        }},
        upsert=True
    )
    # [PLIVO COMMENTED OUT - SWITCHED TO TWILIO]
    # if master_id:
    #     await plivo_numbers_collection.update_many(
    #         {"deviceConnectionCode": code},
    #         {"$set": {"masterId": master_id, "updatedAt": datetime.now(timezone.utc)}}
    #     )
    #     try:
    #         await ensure_master_sip_endpoint(master_id)
    #     except Exception:
    #         pass
    # Link any SIM forwarding rules already provisioned for this user device to this Master (Twilio)
    if master_id:
        await twilio_numbers_collection.update_many(
            {"deviceConnectionCode": code},
            {"$set": {"masterId": master_id, "updatedAt": datetime.now(timezone.utc)}}
        )
        try:
            await ensure_master_twilio_identity(master_id)
        except Exception:
            pass
    
    return {
        "success": True,
        "message": f"Device {code} paired and connected successfully to master without restrictions",
        "deviceConnectionCode": code
    }

@app.get("/api/admin/devices", summary="Get list of all devices connected to master")
async def list_devices(current=Depends(get_current_user)):
    master_id = current.get("sub")
    
    # Retrieve devices paired to this master or all available devices
    cursor = devices_collection.find({"$or": [{"masterId": master_id}, {"masterId": {"$exists": True}}]})
    device_list = await cursor.to_list(100)
    
    result = []
    now_utc = datetime.now(timezone.utc)
    for d in device_list:
        code = d.get("deviceConnectionCode")
        active_call = d.get("activeCall")
        last_ended_call = d.get("lastEndedCall")

        # Auto-expire any stale activeCall older than 120 seconds
        if isinstance(active_call, dict):
            updated_at = active_call.get("updatedAt")
            is_stale = False
            if isinstance(updated_at, datetime):
                if updated_at.tzinfo is None:
                    updated_at = updated_at.replace(tzinfo=timezone.utc)
                if (now_utc - updated_at).total_seconds() > 120:
                    is_stale = True
            elif isinstance(updated_at, str):
                try:
                    parsed_dt = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                    if parsed_dt.tzinfo is None:
                        parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
                    if (now_utc - parsed_dt).total_seconds() > 120:
                        is_stale = True
                except Exception:
                    pass
            if is_stale:
                ended_doc = {
                    **active_call,
                    "phase": "ended",
                    "endedAt": now_utc,
                }
                last_ended_call = ended_doc
                active_call = None
                if code:
                    await devices_collection.update_one(
                        {"deviceConnectionCode": code},
                        {"$set": {"activeCall": None, "lastEndedCall": ended_doc}},
                    )

        result.append({
            "deviceId": code,
            "deviceName": d.get("deviceName", "Device"),
            "deviceType": d.get("deviceType", "Mobile"),
            "isPrimary": False,
            "status": "active" if d.get("isOnline", True) else "inactive",
            "phoneNumber": d.get("phoneNumber"),
            "activeCall": serialize_doc(active_call) if isinstance(active_call, dict) else None,
            "lastEndedCall": serialize_doc(last_ended_call) if isinstance(last_ended_call, dict) else None,
            "batteryLevel": d.get("batteryLevel", 100),
            "isCharging": bool(d.get("isCharging", False)),
            "isPlugged": bool(d.get("isPlugged", False) or d.get("isCharging", False)),
        })
        
    return {
        "success": True,
        "devices": result
    }

@app.post("/api/auth/update-device", summary="Update device details from user side")
async def update_device(req: UpdateDeviceRequest, current=Depends(get_current_user)):
    user_id = current.get("sub")
    await users_collection.update_one(
        {"_id": ObjectId(user_id) if ObjectId.is_valid(user_id) else None},
        {"$set": {
            "deviceName": req.deviceName,
            "deviceType": req.deviceType,
            "updatedAt": datetime.now(timezone.utc)
        }}
    )
    await devices_collection.update_one(
        {"userId": user_id},
        {"$set": {
            "deviceName": req.deviceName,
            "deviceType": req.deviceType,
            "updatedAt": datetime.now(timezone.utc)
        }}
    )
    return {"success": True, "message": "Device updated successfully"}

@app.post("/api/user/device-status", summary="Update live battery and connection status from user device")
async def update_device_status(req: DeviceStatusUpdateRequest, current=Depends(get_current_user)):
    code = req.deviceConnectionCode or req.roomCode
    if not code:
        user_id = current.get("sub")
        phone = current.get("phoneNumber")
        query = []
        if user_id and ObjectId.is_valid(user_id):
            query.append({"_id": ObjectId(user_id)})
        if phone:
            query.append({"phoneNumber": phone})
        if query:
            user_doc = await users_collection.find_one({"$or": query})
            code = user_doc.get("deviceConnectionCode") if user_doc else None

    if code:
        is_charging = bool(req.isCharging)
        is_plugged = bool(req.isPlugged or req.isCharging)
        bat_level = int(req.batteryLevel) if req.batteryLevel is not None else 100
        await devices_collection.update_one(
            {"deviceConnectionCode": code},
            {"$set": {
                "batteryLevel": bat_level,
                "isCharging": is_charging,
                "isPlugged": is_plugged,
                "isOnline": True,
                "updatedAt": datetime.now(timezone.utc)
            }},
            upsert=True
        )
    return {"success": True, "message": "Device status updated"}

# ==============================================================================
# 5. PLANS & CATALOG (Always unlocked / Free)
# ==============================================================================

@app.post("/api/admin/getactiveplans")
@app.get("/api/admin/getactiveplans")
async def get_active_plans():
    return {
        "success": True,
        "message": "Plans fetched successfully",
        "plansData": [
            {
                "_id": "unlimited_free_plan",
                "planName": "Unlimited Devices Plan",
                "price": "0",
                "numberOfDevices": "999",
                "planDuration": "365",
                "status": "active",
                "priority": "1"
            }
        ],
        "charges": {"gst": "0", "platFormFree": "0"}
    }

# ==============================================================================
# 6. WEBRTC SIGNALING WEBSOCKET (Replaces Firebase Realtime Database)
# ==============================================================================

@app.websocket("/ws/signaling/{room_code}/{role}")
async def websocket_signaling(websocket: WebSocket, room_code: str, role: str):
    """
    Hybrid P2P WebRTC (STUN) + FastAPI WebSocket Frame & Control Relay:
    - WebRTC SDP/ICE signaling (offer, answer, ice-candidate)
    - Zero-buffer binary & JSON video frame relay (video-frame, frame-ack)
    - Remote touch & system controls (remote-input, remote-system-action)
    - Live Master-to-User reflection (whiteboard-draw, whiteboard-clear, laser-pointer,
      master-recording, master-screenshot, chat-message, remote-clipboard, remote-hardware)
    """
    room_code = room_code.upper()
    is_user_role = role.lower().startswith("user")
    await signaling_manager.connect(room_code, role, websocket)

    # Update device online state in MongoDB
    if is_user_role:
        await devices_collection.update_one(
            {"deviceConnectionCode": room_code},
            {"$set": {"isOnline": True}},
            upsert=True
        )

    try:
        while True:
            ws_msg = await websocket.receive()
            if ws_msg.get("type") == "websocket.disconnect":
                break

            bytes_data = ws_msg.get("bytes")
            if bytes_data is not None:
                # Direct binary JPEG frame relay with zero buffering
                await signaling_manager.relay_frame(room_code, role, bytes_data)
                continue

            text_data = ws_msg.get("text")
            if not text_data:
                continue

            try:
                data = json.loads(text_data)
            except json.JSONDecodeError:
                continue

            # Synchronize activeCall / lastEndedCall in MongoDB if call_alert arrives via WebSocket
            ev_type = data.get("event") or data.get("type")
            if ev_type == "call_alert" and isinstance(data.get("data"), dict):
                c_data = data["data"]
                c_phase = str(c_data.get("phase", "ended")).lower()
                if c_phase in ("ringing", "active"):
                    await devices_collection.update_one(
                        {"deviceConnectionCode": room_code},
                        {"$set": {
                            "activeCall": {
                                "roomCode": room_code,
                                "callerName": c_data.get("callerName", "Incoming Call"),
                                "callerNumber": c_data.get("callerNumber", ""),
                                "type": c_data.get("type", "incoming_call"),
                                "phase": c_phase,
                                "isSpam": bool(c_data.get("isSpam", False)),
                                "timestamp": c_data.get("timestamp") or int(datetime.now(timezone.utc).timestamp() * 1000),
                                "updatedAt": datetime.now(timezone.utc),
                            },
                            "isOnline": True,
                        }},
                        upsert=True,
                    )
                else:
                    await devices_collection.update_one(
                        {"deviceConnectionCode": room_code},
                        {"$set": {
                            "activeCall": None,
                            "lastEndedCall": {
                                "roomCode": room_code,
                                "callerName": c_data.get("callerName", "Caller"),
                                "callerNumber": c_data.get("callerNumber", ""),
                                "type": c_data.get("type", "incoming_call"),
                                "phase": "ended",
                                "isSpam": bool(c_data.get("isSpam", False)),
                                "timestamp": c_data.get("timestamp") or int(datetime.now(timezone.utc).timestamp() * 1000),
                                "endedAt": datetime.now(timezone.utc),
                            },
                        }},
                    )

            # Synchronize battery percentage & plugged state in MongoDB
            if ev_type in ("battery_status", "device_status"):
                b_level = data.get("batteryLevel")
                if b_level is None and isinstance(data.get("data"), dict):
                    b_level = data["data"].get("batteryLevel")
                    b_charging = bool(data["data"].get("isCharging", False))
                    b_plugged = bool(data["data"].get("isPlugged", False) or b_charging)
                else:
                    b_charging = bool(data.get("isCharging", False))
                    b_plugged = bool(data.get("isPlugged", False) or b_charging)

                if b_level is not None:
                    await devices_collection.update_one(
                        {"deviceConnectionCode": room_code},
                        {"$set": {
                            "batteryLevel": int(b_level),
                            "isCharging": b_charging,
                            "isPlugged": b_plugged,
                            "isOnline": True,
                            "updatedAt": datetime.now(timezone.utc),
                        }},
                        upsert=True,
                    )

            # Forward event to peer participant
            await signaling_manager.relay_message(room_code, role, data)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"⚠️ WebSocket error in room '{room_code}' ({role}): {e}")
    finally:
        really_disconnected = signaling_manager.disconnect(room_code, role, websocket)
        if is_user_role and really_disconnected:
            await devices_collection.update_one(
                {"deviceConnectionCode": room_code},
                {"$set": {"isOnline": False}}
            )

# ==============================================================================
# 7. CALL NOTIFICATION & REMOTE TRANSCRIPTION RELAYS
# ==============================================================================

@app.post("/api/call/notify", summary="User device notifies master of incoming/outgoing call or message")
async def notify_call_event(data: dict):
    """
    Receives call events from user device:
    {
      "roomCode": "C2H6YU",
      "callerName": "John Doe",
      "callerNumber": "+1234567890",
      "type": "incoming_call" | "message",
      "phase": "ringing" | "active" | "ended"
    }
    """
    room_code = data.get("roomCode", "").upper()
    caller_name = data.get("callerName", "Incoming Call")
    caller_number = data.get("callerNumber", "")
    phase = data.get("phase", "ringing")
    call_type = data.get("type", "incoming_call")
    is_spam = bool(data.get("isSpam", False))

    # Persist active call state on the device document so Master's home screen poll sees it immediately
    if room_code:
        if phase in ("ringing", "active"):
            await devices_collection.update_one(
                {"deviceConnectionCode": room_code},
                {"$set": {
                    "activeCall": {
                        "roomCode": room_code,
                        "callerName": caller_name,
                        "callerNumber": caller_number,
                        "type": call_type,
                        "phase": phase,
                        "isSpam": is_spam,
                        "timestamp": data.get("timestamp") or int(datetime.now(timezone.utc).timestamp() * 1000),
                        "updatedAt": datetime.now(timezone.utc)
                    },
                    "isOnline": True
                }},
                upsert=True
            )
        else:
            prev_doc = await devices_collection.find_one({"deviceConnectionCode": room_code})
            prev_active = (prev_doc or {}).get("activeCall") or {}
            resolved_name = caller_name if caller_name not in ("", "Incoming Call", "Outgoing Call", "Unknown") else (prev_active.get("callerName") or caller_name or "Caller")
            resolved_num = caller_number if caller_number not in ("", "Active Call", "Unknown") else (prev_active.get("callerNumber") or caller_number)
            await devices_collection.update_one(
                {"deviceConnectionCode": room_code},
                {"$set": {
                    "activeCall": None,
                    "lastEndedCall": {
                        "roomCode": room_code,
                        "callerName": resolved_name,
                        "callerNumber": resolved_num,
                        "type": call_type or prev_active.get("type", "incoming_call"),
                        "phase": "ended",
                        "isSpam": is_spam or bool(prev_active.get("isSpam", False)),
                        "timestamp": data.get("timestamp") or int(datetime.now(timezone.utc).timestamp() * 1000),
                        "endedAt": datetime.now(timezone.utc),
                    }
                }}
            )
            data["callerName"] = resolved_name
            data["callerNumber"] = resolved_num
            data["phase"] = "ended"

    # 1. Real-time WebSocket relay to connected Master
    await signaling_manager.relay_message(room_code, "user", {
        "type": "call_alert",
        "data": data
    })

    # 2. Push Notification via FCM to Master (even if Master app is in background or closed)
    try:
        # Find master paired with this device
        dev = await devices_collection.find_one({"deviceConnectionCode": room_code})
        if dev and dev.get("masterId"):
            master_id = dev["masterId"]
            admin = await admins_collection.find_one({
                "$or": [
                    {"_id": ObjectId(master_id) if ObjectId.is_valid(master_id) else None},
                    {"phoneNumber": master_id}
                ]
            })
            if admin and admin.get("fcmToken"):
                master_fcm_token = admin["fcmToken"]
                # Send FCM notification
                try:
                    import firebase_admin
                    from firebase_admin import messaging
                    
                    spam_prefix = "⚠️ [SPAM] " if is_spam else "📞 "
                    message = messaging.Message(
                        notification=messaging.Notification(
                            title=f"{spam_prefix}Call on {dev.get('deviceName', room_code)}",
                            body=f"{caller_name} ({caller_number}) is {phase}!"
                        ),
                        data={
                            "type": "call_alert",
                            "roomCode": room_code,
                            "callerName": str(caller_name),
                            "callerNumber": str(caller_number),
                            "phase": str(phase),
                            "isSpam": "true" if is_spam else "false"
                        },
                        token=master_fcm_token,
                    )
                    messaging.send(message)
                    print(f"📲 [FCM] Sent call notification to Master: {caller_name}")
                except Exception as fcm_err:
                    print(f"⚠️ [FCM] Notice: Firebase credentials not initialized yet ({fcm_err}). Waiting for google_services.json.")
    except Exception as e:
        print(f"Error checking master FCM: {e}")

    return {"success": True, "message": "Call alert dispatched to master via WebSocket and FCM"}

@app.post("/api/call/transcript-chunk", summary="Stream live transcript segment to master")
async def stream_transcript(data: dict):
    """
    Relays real-time call transcript chunks:
    {
      "roomCode": "C2H6YU",
      "speaker": "Caller" | "User",
      "text": "Hello, how are you?",
      "isFinal": true,
      "timestamp": 12345678
    }
    """
    room_code = data.get("roomCode", "").upper()
    raw_text = str(data.get("text", "")).strip()
    if raw_text:
        rom_text, det_lang = to_romanized(raw_text)
        data["romanized"] = rom_text
        if not data.get("language") or data.get("language") == "auto":
            data["language"] = det_lang

    await signaling_manager.relay_message(room_code, "user", {
        "type": "transcript_chunk",
        "data": data
    })
    # Also forward to any /ws/listener/{room_code} subscribers
    speaker_str = str(data.get("speaker", "Caller"))
    role_str = "you" if speaker_str.lower() in ("you", "user", "speaker 1", "speaker 0") else "peer"
    await call_stream_manager.broadcast_to_listeners(room_code, json.dumps({
        "type": "transcript",
        "id": data.get("timestamp") or int(datetime.now(timezone.utc).timestamp() * 1000),
        "text": raw_text,
        "romanized": data.get("romanized", ""),
        "speaker": speaker_str,
        "role": role_str,
        "ts": data.get("timestamp") or int(datetime.now(timezone.utc).timestamp() * 1000),
        "isFinal": bool(data.get("isFinal", True)),
        "language": data.get("language", "auto"),
    }))
    return {"success": True, "message": "Transcript chunk relayed"}

@app.post("/api/call/transcribe-audio", summary="Free universal speech transcription without third-party APIs")
async def transcribe_call_audio(
    file: UploadFile = File(...),
    roomCode: str = Form(""),
    speaker: str = Form("Caller"),
    language: str = Form("auto")
):
    """
    100% Free self-hosted speech transcription supporting any language (Telugu, Hindi, English, etc.)
    with automatic Romanized English transliteration ('Hi ra tinava?').
    """
    audio_bytes = await file.read()
    result = transcribe_audio_bytes(audio_bytes, filename=file.filename or "audio.wav", language=language)
    
    if result.get("success") and roomCode.strip():
        code = roomCode.strip().upper()
        payload = {
            "roomCode": code,
            "speaker": speaker,
            "text": result.get("text", ""),
            "romanized": result.get("romanized", ""),
            "language": result.get("language", "auto"),
            "isFinal": True,
            "timestamp": int(datetime.now(timezone.utc).timestamp() * 1000)
        }
        await stream_transcript(payload)

    return result


# ==============================================================================
# 7B. CALL_TRACKING BINARY PCM16 & JSON STREAMING RELAY (/ws/transcriber & /ws/listener)
# ==============================================================================

class CallTrackingUserSession:
    def __init__(self, user_id: str):
        self.user_id = user_id.upper()
        self.transcriber: WebSocket | None = None
        self.listeners: set[WebSocket] = set()
        self.latest_state: dict = {
            "phase": "idle",
            "peerName": None,
            "peerNumber": None,
            "youName": "You",
            "outgoing": False,
            "startedAt": 0,
            "language": "auto",
            "segments": [],
            "partial": None,
        }


class CallTrackingConnectionManager:
    def __init__(self):
        self.active_sessions: dict[str, CallTrackingUserSession] = {}

    def get_or_create(self, user_id: str) -> CallTrackingUserSession:
        uid = user_id.strip().upper()
        if uid not in self.active_sessions:
            self.active_sessions[uid] = CallTrackingUserSession(uid)
        return self.active_sessions[uid]

    async def connect_transcriber(self, websocket: WebSocket, user_id: str) -> CallTrackingUserSession:
        await websocket.accept()
        session = self.get_or_create(user_id)
        session.transcriber = websocket
        print(f"🎙️ [CallTranscriber Connected] Room/User: {session.user_id}")
        return session

    async def connect_listener(self, websocket: WebSocket, user_id: str) -> CallTrackingUserSession:
        await websocket.accept()
        session = self.get_or_create(user_id)
        session.listeners.add(websocket)
        print(f"🎧 [CallListener Connected] Room/User: {session.user_id} (listeners={len(session.listeners)})")
        hello_data = {
            "type": "hello",
            "user_id": session.user_id,
            "online": session.transcriber is not None,
            **session.latest_state,
        }
        try:
            await websocket.send_text(json.dumps(hello_data))
        except Exception:
            pass
        return session

    def disconnect_transcriber(self, user_id: str):
        uid = user_id.strip().upper()
        if uid in self.active_sessions:
            session = self.active_sessions[uid]
            session.transcriber = None
            session.latest_state["phase"] = "idle"
            session.latest_state["partial"] = None

    def disconnect_listener(self, websocket: WebSocket, user_id: str):
        uid = user_id.strip().upper()
        if uid in self.active_sessions:
            session = self.active_sessions[uid]
            session.listeners.discard(websocket)
            if not session.listeners and session.transcriber is None:
                del self.active_sessions[uid]

    async def broadcast_to_listeners(self, user_id: str, message: str | bytes):
        uid = user_id.strip().upper()
        session = self.active_sessions.get(uid)
        if not session or not session.listeners:
            return
        dead = []
        for listener in list(session.listeners):
            try:
                if isinstance(message, (bytes, bytearray)):
                    await listener.send_bytes(message)
                else:
                    await listener.send_text(message)
            except Exception:
                dead.append(listener)
        for d in dead:
            session.listeners.discard(d)


call_stream_manager = CallTrackingConnectionManager()


@app.get("/users", summary="List active call_tracking transcriber sessions")
async def list_call_streaming_users():
    users_list = []
    for uid, session in call_stream_manager.active_sessions.items():
        state = session.latest_state
        users_list.append({
            "user_id": uid,
            "online": session.transcriber is not None,
            "in_call": state.get("phase") == "active",
            "phase": state.get("phase", "idle"),
            "peer_name": state.get("peerName") or state.get("name"),
            "peer_number": state.get("peerNumber") or state.get("number"),
            "you_name": state.get("youName", "You"),
            "listeners_count": len(session.listeners),
        })
    return {"users": users_list}


@app.websocket("/ws/transcriber/{user_id}")
async def websocket_call_transcriber(websocket: WebSocket, user_id: str):
    """WebSocket endpoint for Call Transcriber (User device). Streams raw PCM16 bytes + JSON transcripts/VAD."""
    import base64
    uid = user_id.strip().upper()
    session = await call_stream_manager.connect_transcriber(websocket, uid)
    try:
        while True:
            msg = await websocket.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            if "text" in msg and msg["text"]:
                text_content = msg["text"]
                try:
                    data = json.loads(text_content)
                    msg_type = data.get("type")
                    if msg_type in ("call", "state", "hello"):
                        for key in ("phase", "peerName", "peerNumber", "name", "number", "youName", "language", "outgoing", "startedAt", "segments", "partial"):
                            if key in data:
                                session.latest_state[key] = data[key]
                        if data.get("phase") == "idle":
                            session.latest_state["partial"] = None
                    elif msg_type == "transcript":
                        raw_t = str(data.get("text", "")).strip()
                        if raw_t:
                            rom_t, det_lang = to_romanized(raw_t)
                            data["romanized"] = rom_t
                            if not data.get("language") or data.get("language") == "auto":
                                data["language"] = det_lang
                            text_content = json.dumps(data)
                        if data.get("isFinal"):
                            segs = list(session.latest_state.get("segments") or [])
                            segs.append(data)
                            if len(segs) > 120:
                                segs = segs[-120:]
                            session.latest_state["segments"] = segs
                            session.latest_state["partial"] = None
                        else:
                            session.latest_state["partial"] = data
                        # Bridge transcript to signaling_manager so Master's main signaling socket receives it too
                        role_val = str(data.get("role", "peer"))
                        speaker_label = "You (User)" if role_val == "you" else (data.get("speaker") or session.latest_state.get("peerName") or "Caller")
                        await signaling_manager.relay_message(uid, "user", {
                            "type": "transcript_chunk",
                            "event": "transcript_chunk",
                            "data": {
                                "roomCode": uid,
                                "speaker": speaker_label,
                                "role": role_val,
                                "text": raw_t,
                                "romanized": data.get("romanized", ""),
                                "isFinal": bool(data.get("isFinal", True)),
                                "language": data.get("language") or session.latest_state.get("language") or "auto",
                                "timestamp": data.get("ts") or int(datetime.now(timezone.utc).timestamp() * 1000),
                            }
                        })
                    elif msg_type == "vad":
                        await signaling_manager.relay_message(uid, "user", {
                            "type": "call_vad",
                            "event": "call_vad",
                            "data": {
                                "roomCode": uid,
                                "you": bool(data.get("you", False)),
                                "peer": bool(data.get("peer", False)),
                            }
                        })
                    elif msg_type == "language":
                        lang_code = data.get("code", "auto")
                        session.latest_state["language"] = lang_code
                except Exception:
                    pass
                await call_stream_manager.broadcast_to_listeners(uid, text_content)
            elif "bytes" in msg and msg["bytes"]:
                raw_pcm = msg["bytes"]
                # 1. Broadcast raw binary PCM16 directly to /ws/listener/{uid} subscribers (lowest latency, zero base64 overhead)
                await call_stream_manager.broadcast_to_listeners(uid, raw_pcm)
                # 2. Only bridge to signaling_manager if no dedicated /ws/listener is connected
                # to prevent duplicate audio packet collisions and lag
                session = call_stream_manager.active_sessions.get(uid)
                if not session or not session.listeners:
                    b64_pcm = base64.b64encode(raw_pcm).decode("ascii")
                    await signaling_manager.relay_audio(uid, "user", json.dumps({
                        "type": "audio-chunk",
                        "event": "audio-chunk",
                        "pcm": b64_pcm,
                        "source": "call",
                    }))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"⚠️ [CallTranscriber WS Error] {uid}: {e}")
    finally:
        call_stream_manager.disconnect_transcriber(uid)
        idle_msg = json.dumps({"type": "state", "phase": "idle", "online": False})
        await call_stream_manager.broadcast_to_listeners(uid, idle_msg)


@app.websocket("/ws/listener/{user_id}")
async def websocket_call_listener(websocket: WebSocket, user_id: str):
    """WebSocket endpoint for Call Listener (Master device)."""
    uid = user_id.strip().upper()
    await call_stream_manager.connect_listener(websocket, uid)
    try:
        while True:
            ws_msg = await websocket.receive()
            if ws_msg.get("type") == "websocket.disconnect":
                break
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        call_stream_manager.disconnect_listener(websocket, uid)

# ==============================================================================
# 8. USER DEVICE NOTIFICATION RELAYS & AUDIT
# ==============================================================================

@app.post("/api/notifications/receive", summary="Receive user device notification and relay to master")
async def receive_device_notification(req: NotificationEventRequest):
    """
    Receives real-time notification (Calls, SMS, WhatsApp, App alerts) from user device.
    Saves in MongoDB and relays to Master via WebSocket and FCM.
    """
    room_code = req.roomCode.strip().upper()
    has_media = bool(req.mediaBase64 or req.hasMedia)
    notification_doc = {
        "roomCode": room_code,
        "deviceConnectionCode": room_code,
        "appName": req.appName or "App",
        "packageName": req.packageName or "",
        "title": req.title or "",
        "body": req.body or "",
        "subText": req.subText or "",
        "bigText": req.bigText or "",
        "category": req.category or "general",
        "postTime": req.postTime or int(datetime.now(timezone.utc).timestamp() * 1000),
        "isOngoing": req.isOngoing or False,
        "mediaBase64": req.mediaBase64,
        "mediaMimeType": req.mediaMimeType or ("image/jpeg" if req.mediaBase64 else None),
        "hasMedia": has_media,
        "extraData": req.extraData or {},
        "createdAt": datetime.now(timezone.utc),
    }

    # 1. Store in database
    await notifications_collection.insert_one(notification_doc)

    # 2. WebSocket Real-time Relay to Master
    await signaling_manager.relay_message(room_code, "user", {
        "type": "notification_alert",
        "data": serialize_doc(notification_doc)
    })

    # 3. Dispatches FCM push notification to Master (if Master app in background)
    try:
        dev = await devices_collection.find_one({"deviceConnectionCode": room_code})
        if dev and dev.get("masterId"):
            master_id = dev["masterId"]
            admin = await admins_collection.find_one({
                "$or": [
                    {"_id": ObjectId(master_id) if ObjectId.is_valid(master_id) else None},
                    {"phoneNumber": master_id}
                ]
            })
            if admin and admin.get("fcmToken"):
                master_fcm_token = admin["fcmToken"]
                try:
                    from firebase_admin import messaging
                    fcm_msg = messaging.Message(
                        notification=messaging.Notification(
                            title=f"🔔 {req.appName or 'Notification'} • {dev.get('deviceName', room_code)}",
                            body=f"{req.title}: {req.body}" if req.title else (req.body or "New notification received")
                        ),
                        data={
                            "type": "notification_alert",
                            "roomCode": room_code,
                            "appName": str(req.appName or ""),
                            "packageName": str(req.packageName or ""),
                            "title": str(req.title or ""),
                            "body": str(req.body or "")
                        },
                        token=master_fcm_token,
                    )
                    messaging.send(fcm_msg)
                    print(f"📲 [FCM] Dispatched notification alert to Master for device {room_code}")
                except Exception as fcm_err:
                    print(f"⚠️ [FCM] Notification relay notice: {fcm_err}")
    except Exception as e:
        print(f"⚠️ Error checking master FCM for notification: {e}")

    return {
        "success": True,
        "message": "Notification saved and dispatched to master",
        "notification": serialize_doc(notification_doc)
    }

@app.get("/api/notifications/device/{room_code}", summary="Fetch all notifications for a specific user device")
async def get_device_notifications(room_code: str):
    code = room_code.strip().upper()
    docs = await notifications_collection.find({"$or": [{"roomCode": code}, {"deviceConnectionCode": code}]}).sort("createdAt", -1).to_list(150)
    return {
        "success": True,
        "roomCode": code,
        "count": len(docs),
        "notifications": [serialize_doc(d) for d in docs]
    }

@app.delete("/api/notifications/device/{room_code}", summary="Clear notifications for a specific user device")
async def clear_device_notifications(room_code: str):
    code = room_code.strip().upper()
    await notifications_collection.delete_many({"$or": [{"roomCode": code}, {"deviceConnectionCode": code}]})
    return {
        "success": True,
        "message": f"Notifications for device {code} cleared successfully"
    }

@app.delete("/api/notifications/{notification_id}", summary="Delete an individual notification")
async def delete_notification(notification_id: str):
    await notifications_collection.delete_one({"_id": ObjectId(notification_id) if ObjectId.is_valid(notification_id) else notification_id})
    return {
        "success": True,
        "message": "Notification deleted"
    }


# 9. TWO-WAY FILE AND IMAGE TRANSFER (Master <-> User)
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.post("/api/files/upload", summary="Upload file for 2-way transfer between Master and User")
async def upload_transfer_file(
    file: UploadFile = File(...),
    room_code: str = Form(...),
    sender: str = Form(...)  # "master" or "user"
):
    code = room_code.strip().upper()
    file_id = f"{uuid.uuid4().hex[:12]}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, file_id)
    
    with open(file_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)
        file_size = len(content)

    download_url = f"/api/files/download/{file_id}"
    
    # Notify peer via WebSocket signaling
    payload = {
        "event": "file-transfer",
        "type": "file-transfer",
        "fileName": file.filename,
        "fileSize": file_size,
        "fileId": file_id,
        "downloadUrl": download_url,
        "sender": sender,
    }
    await signaling_manager.relay_message(code, sender, payload)

    return {
        "success": True,
        "message": "File uploaded and dispatched to peer",
        "fileId": file_id,
        "fileName": file.filename,
        "fileSize": file_size,
        "downloadUrl": download_url,
    }

@app.get("/api/files/download/{file_id}", summary="Download transferred file")
async def download_transfer_file(file_id: str):
    file_path = os.path.join(UPLOAD_DIR, os.path.basename(file_id))
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    
    original_name = file_id.split("_", 1)[-1] if "_" in file_id else file_id
    return FileResponse(file_path, filename=original_name)


# ==============================================================================
# [PLIVO COMMENTED OUT - SWITCHED TO TWILIO]
# 10. PLIVO VIRTUAL NUMBERS, MULTI-SIM CALL FORWARDING & MASTER SIP
# ==============================================================================

# @app.post("/api/plivo/provision-sim", summary="Assign or buy a Plivo virtual number for a user SIM slot")
# async def api_plivo_provision_sim(req: dict):
#     device_code = str(req.get("deviceConnectionCode") or req.get("roomCode") or "").strip().upper()
#     sim_slot = int(req.get("simSlot", 0) or 0)
#     subscription_id = int(req.get("subscriptionId", -1) or -1)
#     carrier_name = str(req.get("carrierName") or "SIM").strip()
#     sim_label = str(req.get("simLabel") or f"SIM {sim_slot + 1}").strip()
#     sim_phone_number = str(req.get("simPhoneNumber") or "").strip()
#     forwarding_mode = str(req.get("forwardingMode") or "all").strip().lower()

#     res = await provision_number_for_sim(
#         device_code=device_code,
#         sim_slot=sim_slot,
#         subscription_id=subscription_id,
#         carrier_name=carrier_name,
#         sim_label=sim_label,
#         sim_phone_number=sim_phone_number,
#         forwarding_mode=forwarding_mode,
#     )
#     return res


# @app.get("/api/plivo/my-sims/{device_code}", summary="Get assigned Plivo virtual numbers & forwarding state for user SIMs")
# async def api_plivo_my_sims(device_code: str):
#     code = device_code.strip().upper()
#     cfg = await get_plivo_config()
#     docs = await plivo_numbers_collection.find({"deviceConnectionCode": code}).to_list(20)
#     dev = await devices_collection.find_one({"deviceConnectionCode": code})
#     master_id = str((dev or {}).get("masterId") or "")
#     return {
#         "success": True,
#         "configured": cfg["configured"],
#         "masterConnected": bool(master_id),
#         "sims": [serialize_doc(d) for d in docs],
#     }


# @app.post("/api/plivo/forwarding-state", summary="Report SIM call forwarding USSD activation state")
# async def api_plivo_forwarding_state(req: dict):
#     device_code = str(req.get("deviceConnectionCode") or "").strip().upper()
#     sim_slot = int(req.get("simSlot", 0) or 0)
#     enabled = bool(req.get("enabled", False))
#     method = str(req.get("method") or "ussd_api").strip()
#     status_msg = str(req.get("message") or "").strip()
#     mode = str(req.get("forwardingMode") or "all").strip().lower()

#     existing = await plivo_numbers_collection.find_one({
#         "deviceConnectionCode": device_code,
#         "simSlot": sim_slot,
#     })
#     if not existing:
#         return {"success": False, "message": "No Plivo number assigned to this SIM slot yet."}

#     num = existing.get("number", "")
#     await plivo_numbers_collection.update_one(
#         {"_id": existing["_id"]},
#         {"$set": {
#             "forwardingEnabled": enabled,
#             "forwardingMethod": method,
#             "forwardingMode": mode,
#             "forwardingLastStatus": status_msg,
#             "ussdCode": build_ussd_code(num, mode=mode, action="enable"),
#             "disableUssdCode": build_ussd_code(num, mode=mode, action="disable"),
#             "updatedAt": datetime.now(timezone.utc),
#         }},
#     )
#     return {"success": True, "forwardingEnabled": enabled, "plivoNumber": num}


# @app.get("/api/plivo/master-sip", summary="Get or provision Master Plivo SIP endpoint credentials")
# async def api_plivo_master_sip(current=Depends(get_current_user)):
#     master_id = current.get("sub") or current.get("phoneNumber") or ""
#     return await ensure_master_sip_endpoint(str(master_id))


# @app.post("/api/plivo/master-fcm", summary="Update Master FCM token for Plivo VoIP wake pushes")
# async def api_plivo_master_fcm(req: dict, current=Depends(get_current_user)):
#     master_id = current.get("sub")
#     fcm_token = str(req.get("fcmToken") or "").strip()
#     if not fcm_token:
#         return {"success": False, "message": "fcmToken is required"}
#     await admins_collection.update_one(
#         {"$or": [
#             {"_id": ObjectId(master_id) if ObjectId.is_valid(str(master_id)) else None},
#             {"phoneNumber": current.get("phoneNumber")},
#         ]},
#         {"$set": {"fcmToken": fcm_token, "updatedAt": datetime.now(timezone.utc)}},
#     )
#     return {"success": True, "message": "Master FCM token updated"}


# @app.get("/api/plivo/call-logs", summary="Get forwarded Plivo call history")
# async def api_plivo_call_logs(device_code: str = "", limit: int = 50):
#     query = {}
#     if device_code.strip():
#         query["deviceConnectionCode"] = device_code.strip().upper()
#     docs = await plivo_calls_collection.find(query).sort("createdAt", -1).to_list(min(limit, 200))
#     return {"success": True, "calls": [serialize_doc(d) for d in docs]}


# async def _parse_plivo_webhook_body(request: Request) -> dict:
#     content_type = (request.headers.get("content-type") or "").lower()
#     data: dict = {}
#     try:
#         if "application/json" in content_type:
#             parsed = await request.json()
#             if isinstance(parsed, dict):
#                 data.update(parsed)
#         else:
#             form = await request.form()
#             data.update({k: v for k, v in form.items()})
#     except Exception:
#         pass
#     for k, v in request.query_params.items():
#         data.setdefault(k, v)
#     return data


# @app.post("/api/plivo/answer", summary="Plivo Voice Answer Webhook returning Dial XML")
# @app.get("/api/plivo/answer")
# @app.post("/plivo/answer")
# @app.get("/plivo/answer")
# async def plivo_answer_webhook(request: Request):
#     form_data = await _parse_plivo_webhook_body(request)
#     xml_body = await handle_plivo_answer_webhook(form_data, signaling_manager)
#     return Response(content=xml_body, media_type="application/xml")


# @app.post("/api/plivo/status", summary="Plivo Voice Hangup / Status Webhook")
# @app.get("/api/plivo/status")
# @app.post("/plivo/status")
# @app.get("/plivo/status")
# async def plivo_status_webhook(request: Request):
#     form_data = await _parse_plivo_webhook_body(request)
#     return await handle_plivo_status_webhook(form_data, signaling_manager)


# @app.get("/api/admin/panel/plivo", summary="Admin Panel Plivo config, virtual numbers & call logs")
# async def get_admin_panel_plivo():
#     cfg = await get_plivo_config()
#     nums = await plivo_numbers_collection.find({}).sort("updatedAt", -1).to_list(500)
#     calls = await plivo_calls_collection.find({}).sort("createdAt", -1).to_list(100)
#     masked_token = ""
#     if cfg["authToken"]:
#         masked_token = ("*" * max(len(cfg["authToken"]) - 4, 4)) + cfg["authToken"][-4:]
#     return {
#         "success": True,
#         "config": {
#             "authId": cfg["authId"],
#             "hasAuthToken": bool(cfg["authToken"]),
#             "authTokenMasked": masked_token,
#             "appId": cfg["appId"],
#             "countryIso": cfg["countryIso"],
#             "numberType": cfg["numberType"],
#             "sipDomain": cfg["sipDomain"],
#             "publicBaseUrl": cfg["publicBaseUrl"],
#             "defaultForwardingMode": cfg["defaultForwardingMode"],
#             "configured": cfg["configured"],
#         },
#         "numbers": [serialize_doc(n) for n in nums],
#         "calls": [serialize_doc(c) for c in calls],
#     }


# @app.post("/api/admin/panel/plivo/config", summary="Save Plivo credentials & auto-sync Application webhooks")
# async def save_admin_panel_plivo_config(req: dict):
#     settings_doc = await settings_collection.find_one({"_id": "app_settings"}) or {}
#     existing = settings_doc.get("plivo") if isinstance(settings_doc.get("plivo"), dict) else {}

#     auth_id = str(req.get("authId") if req.get("authId") is not None else existing.get("authId") or "").strip()
#     raw_token = str(req.get("authToken") or "").strip()
#     auth_token = existing.get("authToken", "") if (not raw_token or raw_token.startswith("*")) else raw_token
#     app_id = str(req.get("appId") if req.get("appId") is not None else existing.get("appId") or "").strip()
#     country_iso = str(req.get("countryIso") or existing.get("countryIso") or "IN").strip().upper()
#     number_type = str(req.get("numberType") or existing.get("numberType") or "local").strip().lower()
#     sip_domain = str(req.get("sipDomain") or existing.get("sipDomain") or "phone.plivo.com").strip()
#     public_base_url = str(req.get("publicBaseUrl") or existing.get("publicBaseUrl") or "https://screensharing-fast-apis-ljg3.onrender.com").strip().rstrip("/")
#     default_mode = str(req.get("defaultForwardingMode") or existing.get("defaultForwardingMode") or "all").strip().lower()

#     new_plivo_cfg = {
#         "authId": auth_id,
#         "authToken": auth_token,
#         "appId": app_id,
#         "countryIso": country_iso,
#         "numberType": number_type,
#         "sipDomain": sip_domain,
#         "publicBaseUrl": public_base_url,
#         "defaultForwardingMode": default_mode,
#     }
#     await settings_collection.update_one(
#         {"_id": "app_settings"},
#         {"$set": {"plivo": new_plivo_cfg, "updatedAt": datetime.now(timezone.utc)}},
#         upsert=True,
#     )

#     synced_app_id = app_id
#     sync_msg = "Plivo configuration saved."
#     if auth_id and auth_token:
#         ensured_id, err = await ensure_plivo_application()
#         if ensured_id:
#             synced_app_id = ensured_id
#             sync_msg = f"Plivo credentials saved & Application '{ensured_id}' webhooks synced!"
#         elif err:
#             sync_msg = f"Saved credentials, but Plivo App sync reported: {err}"

#     return {"success": True, "appId": synced_app_id, "message": sync_msg}


# @app.post("/api/admin/panel/plivo/pool-number", summary="Add or assign a pre-purchased Plivo virtual number into pool")
# async def add_admin_plivo_pool_number(req: dict):
#     raw_num = str(req.get("number") or "").strip()
#     num = format_e164(raw_num)
#     if not num:
#         return {"success": False, "message": "Valid phone number is required"}
#     device_code = str(req.get("deviceConnectionCode") or "").strip().upper()
#     sim_slot = int(req.get("simSlot", 0) or 0)
#     sim_label = str(req.get("simLabel") or f"SIM {sim_slot + 1}").strip()

#     doc = {
#         "number": num,
#         "status": "assigned" if device_code else "available",
#         "deviceConnectionCode": device_code,
#         "simSlot": sim_slot if device_code else 0,
#         "simLabel": sim_label if device_code else "",
#         "source": "manual_pool",
#         "forwardingEnabled": False,
#         "ussdCode": build_ussd_code(num, mode="all", action="enable"),
#         "disableUssdCode": build_ussd_code(num, mode="all", action="disable"),
#         "updatedAt": datetime.now(timezone.utc),
#     }
#     if device_code:
#         dev = await devices_collection.find_one({"deviceConnectionCode": device_code})
#         if dev and dev.get("masterId"):
#             doc["masterId"] = str(dev["masterId"])

#     await plivo_numbers_collection.update_one(
#         {"number": num},
#         {"$set": doc, "$setOnInsert": {"createdAt": datetime.now(timezone.utc)}},
#         upsert=True,
#     )
#     return {"success": True, "number": num, "message": f"Plivo number {num} saved ({doc['status']})."}


# @app.delete("/api/admin/panel/plivo/number/{number}", summary="Release / remove a Plivo number mapping")
# async def delete_admin_plivo_number(number: str):
#     clean = format_e164(number)
#     await plivo_numbers_collection.delete_many({"$or": [{"number": clean}, {"number": number}]})
#     return {"success": True, "message": f"Removed mapping for {clean or number}"}


# ==============================================================================
# 11. TWILIO VIRTUAL NUMBERS, MULTI-SIM CALL FORWARDING & MASTER VOICE SDK
# ==============================================================================

@app.post("/api/twilio/provision-sim", summary="Assign or buy a Twilio virtual number for a user SIM slot")
async def api_twilio_provision_sim(req: dict):
    device_code = str(req.get("deviceConnectionCode") or req.get("roomCode") or "").strip().upper()
    sim_slot = int(req.get("simSlot", 0) or 0)
    subscription_id = int(req.get("subscriptionId", -1) or -1)
    carrier_name = str(req.get("carrierName") or "SIM").strip()
    sim_label = str(req.get("simLabel") or f"SIM {sim_slot + 1}").strip()
    sim_phone_number = str(req.get("simPhoneNumber") or "").strip()
    forwarding_mode = str(req.get("forwardingMode") or "all").strip().lower()

    return await provision_number_for_sim(
        device_code=device_code,
        sim_slot=sim_slot,
        subscription_id=subscription_id,
        carrier_name=carrier_name,
        sim_label=sim_label,
        sim_phone_number=sim_phone_number,
        forwarding_mode=forwarding_mode,
    )


@app.get("/api/twilio/my-sims/{device_code}", summary="Get assigned Twilio virtual numbers & forwarding state for user SIMs")
async def api_twilio_my_sims(device_code: str):
    code = device_code.strip().upper()
    cfg = await get_twilio_config()
    docs = await twilio_numbers_collection.find({"deviceConnectionCode": code}).to_list(20)
    dev = await devices_collection.find_one({"deviceConnectionCode": code})
    master_id = str((dev or {}).get("masterId") or "")
    return {
        "success": True,
        "configured": cfg["configured"],
        "masterConnected": bool(master_id),
        "sims": [serialize_doc(d) for d in docs],
    }


@app.post("/api/twilio/forwarding-state", summary="Report SIM call forwarding USSD activation state")
async def api_twilio_forwarding_state(req: dict):
    device_code = str(req.get("deviceConnectionCode") or "").strip().upper()
    sim_slot = int(req.get("simSlot", 0) or 0)
    enabled = bool(req.get("enabled", False))
    method = str(req.get("method") or "ussd_api").strip()
    status_msg = str(req.get("message") or "").strip()
    mode = str(req.get("forwardingMode") or "all").strip().lower()

    existing = await twilio_numbers_collection.find_one({
        "deviceConnectionCode": device_code,
        "simSlot": sim_slot,
    })
    if not existing:
        return {"success": False, "message": "No Twilio number assigned to this SIM slot yet."}

    num = existing.get("number", "")
    await twilio_numbers_collection.update_one(
        {"_id": existing["_id"]},
        {"$set": {
            "forwardingEnabled": enabled,
            "forwardingMethod": method,
            "forwardingMode": mode,
            "forwardingLastStatus": status_msg,
            "ussdCode": build_ussd_code(num, mode=mode, action="enable"),
            "disableUssdCode": build_ussd_code(num, mode=mode, action="disable"),
            "updatedAt": datetime.now(timezone.utc),
        }},
    )
    return {"success": True, "forwardingEnabled": enabled, "virtualNumber": num}


@app.get("/api/twilio/token", summary="Get Master Twilio Voice Access Token JWT & Client Identity")
async def api_twilio_token(current=Depends(get_current_user)):
    master_id = current.get("sub") or current.get("phoneNumber") or ""
    return await ensure_master_twilio_identity(str(master_id))


@app.post("/api/twilio/master-fcm", summary="Update Master FCM token for Twilio Voice push invites")
async def api_twilio_master_fcm(req: dict, current=Depends(get_current_user)):
    master_id = current.get("sub")
    fcm_token = str(req.get("fcmToken") or "").strip()
    if not fcm_token:
        return {"success": False, "message": "fcmToken is required"}
    await admins_collection.update_one(
        {"$or": [
            {"_id": ObjectId(master_id) if ObjectId.is_valid(str(master_id)) else None},
            {"phoneNumber": current.get("phoneNumber")},
        ]},
        {"$set": {"fcmToken": fcm_token, "updatedAt": datetime.now(timezone.utc)}},
    )
    return {"success": True, "message": "Master FCM token updated"}


@app.get("/api/twilio/call-logs", summary="Get forwarded Twilio call history")
async def api_twilio_call_logs(device_code: str = "", limit: int = 50):
    query = {}
    if device_code.strip():
        query["deviceConnectionCode"] = device_code.strip().upper()
    docs = await twilio_calls_collection.find(query).sort("createdAt", -1).to_list(min(limit, 200))
    return {"success": True, "calls": [serialize_doc(d) for d in docs]}


async def _parse_twilio_webhook_body(request: Request) -> dict:
    content_type = (request.headers.get("content-type") or "").lower()
    data: dict = {}
    try:
        if "application/json" in content_type:
            parsed = await request.json()
            if isinstance(parsed, dict):
                data.update(parsed)
        else:
            form = await request.form()
            data.update({k: v for k, v in form.items()})
    except Exception:
        pass
    for k, v in request.query_params.items():
        data.setdefault(k, v)
    return data


@app.post("/api/twilio/voice", summary="Twilio Voice Webhook returning TwiML Dial Client XML")
@app.get("/api/twilio/voice")
@app.post("/twilio/voice")
@app.get("/twilio/voice")
async def twilio_voice_webhook(request: Request):
    form_data = await _parse_twilio_webhook_body(request)
    xml_body = await handle_twilio_voice_webhook(form_data, signaling_manager)
    return Response(content=xml_body, media_type="application/xml")


@app.post("/api/twilio/status", summary="Twilio Voice Dial/Status Callback Webhook")
@app.get("/api/twilio/status")
@app.post("/twilio/status")
@app.get("/twilio/status")
async def twilio_status_webhook(request: Request):
    form_data = await _parse_twilio_webhook_body(request)
    await handle_twilio_status_webhook(form_data, signaling_manager)
    return Response(content='<?xml version="1.0" encoding="UTF-8"?><Response/>', media_type="application/xml")


@app.get("/api/admin/panel/twilio", summary="Admin Panel Twilio config, virtual numbers & call logs")
async def get_admin_panel_twilio():
    cfg = await get_twilio_config()
    nums = await twilio_numbers_collection.find({}).sort("updatedAt", -1).to_list(500)
    calls = await twilio_calls_collection.find({}).sort("createdAt", -1).to_list(100)
    masked_token = ("*" * max(len(cfg["authToken"]) - 4, 4)) + cfg["authToken"][-4:] if cfg["authToken"] else ""
    masked_secret = ("*" * max(len(cfg["apiKeySecret"]) - 4, 4)) + cfg["apiKeySecret"][-4:] if cfg["apiKeySecret"] else ""
    return {
        "success": True,
        "config": {
            "accountSid": cfg["accountSid"],
            "hasAuthToken": bool(cfg["authToken"]),
            "authTokenMasked": masked_token,
            "apiKeySid": cfg["apiKeySid"],
            "apiKeySecretMasked": masked_secret,
            "twimlAppSid": cfg["twimlAppSid"],
            "pushCredentialSid": cfg["pushCredentialSid"],
            "countryIso": cfg["countryIso"],
            "numberType": cfg["numberType"],
            "publicBaseUrl": cfg["publicBaseUrl"],
            "defaultForwardingMode": cfg["defaultForwardingMode"],
            "configured": cfg["configured"],
        },
        "numbers": [serialize_doc(n) for n in nums],
        "calls": [serialize_doc(c) for c in calls],
    }


@app.post("/api/admin/panel/twilio/config", summary="Save Twilio credentials & auto-create TwiML App + API Key")
async def save_admin_panel_twilio_config(req: dict):
    settings_doc = await settings_collection.find_one({"_id": "app_settings"}) or {}
    existing = settings_doc.get("twilio") if isinstance(settings_doc.get("twilio"), dict) else {}

    account_sid = str(req.get("accountSid") if req.get("accountSid") is not None else existing.get("accountSid") or "").strip()
    raw_token = str(req.get("authToken") or "").strip()
    auth_token = existing.get("authToken", "") if (not raw_token or raw_token.startswith("*")) else raw_token

    api_key_sid = str(req.get("apiKeySid") if req.get("apiKeySid") is not None else existing.get("apiKeySid") or "").strip()
    raw_secret = str(req.get("apiKeySecret") or "").strip()
    api_key_secret = existing.get("apiKeySecret", "") if (not raw_secret or raw_secret.startswith("*")) else raw_secret

    twiml_app_sid = str(req.get("twimlAppSid") if req.get("twimlAppSid") is not None else existing.get("twimlAppSid") or "").strip()
    push_cred_sid = str(req.get("pushCredentialSid") if req.get("pushCredentialSid") is not None else existing.get("pushCredentialSid") or "").strip()
    country_iso = str(req.get("countryIso") or existing.get("countryIso") or "US").strip().upper()
    number_type = str(req.get("numberType") or existing.get("numberType") or "local").strip().lower()
    public_base_url = str(req.get("publicBaseUrl") or existing.get("publicBaseUrl") or "https://screensharing-fast-apis-ljg3.onrender.com").strip().rstrip("/")
    default_mode = str(req.get("defaultForwardingMode") or existing.get("defaultForwardingMode") or "all").strip().lower()

    new_cfg = {
        "accountSid": account_sid,
        "authToken": auth_token,
        "apiKeySid": api_key_sid,
        "apiKeySecret": api_key_secret,
        "twimlAppSid": twiml_app_sid,
        "pushCredentialSid": push_cred_sid,
        "countryIso": country_iso,
        "numberType": number_type,
        "publicBaseUrl": public_base_url,
        "defaultForwardingMode": default_mode,
    }
    await settings_collection.update_one(
        {"_id": "app_settings"},
        {"$set": {"twilio": new_cfg, "updatedAt": datetime.now(timezone.utc)}},
        upsert=True,
    )

    sync_msg = "Twilio configuration saved."
    if account_sid and auth_token:
        cfg_res, err = await ensure_twilio_infrastructure()
        if err:
            sync_msg = f"Saved credentials, but Twilio setup reported: {err}"
        else:
            sync_msg = f"Twilio synced! TwiML App={cfg_res.get('twimlAppSid', '')}, API Key={cfg_res.get('apiKeySid', '')}"

    return {"success": True, "message": sync_msg}


@app.post("/api/admin/panel/twilio/pool-number", summary="Add or assign an owned Twilio virtual number into pool")
async def add_admin_twilio_pool_number(req: dict):
    raw_num = str(req.get("number") or "").strip()
    num = format_e164(raw_num)
    if not num:
        return {"success": False, "message": "Valid phone number is required"}
    device_code = str(req.get("deviceConnectionCode") or "").strip().upper()
    sim_slot = int(req.get("simSlot", 0) or 0)
    sim_label = str(req.get("simLabel") or f"SIM {sim_slot + 1}").strip()

    doc = {
        "number": num,
        "status": "assigned" if device_code else "available",
        "deviceConnectionCode": device_code,
        "simSlot": sim_slot if device_code else 0,
        "simLabel": sim_label if device_code else "",
        "source": "manual_pool",
        "forwardingEnabled": False,
        "ussdCode": build_ussd_code(num, mode="all", action="enable"),
        "disableUssdCode": build_ussd_code(num, mode="all", action="disable"),
        "updatedAt": datetime.now(timezone.utc),
    }
    if device_code:
        dev = await devices_collection.find_one({"deviceConnectionCode": device_code})
        if dev and dev.get("masterId"):
            doc["masterId"] = str(dev["masterId"])

    await twilio_numbers_collection.update_one(
        {"number": num},
        {"$set": doc, "$setOnInsert": {"createdAt": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return {"success": True, "number": num, "message": f"Twilio number {num} saved ({doc['status']})."}


@app.delete("/api/admin/panel/twilio/number/{number}", summary="Release / remove a Twilio number mapping")
async def delete_admin_twilio_number(number: str):
    clean = format_e164(number)
    await twilio_numbers_collection.delete_many({"$or": [{"number": clean}, {"number": number}]})
    return {"success": True, "message": f"Removed mapping for {clean or number}"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=SERVER_HOST, port=SERVER_PORT, reload=True)
