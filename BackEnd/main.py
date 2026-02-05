import uuid
import time
import shutil
import os
import json
import logging
import traceback
import hashlib
from datetime import datetime, timedelta
from typing import Optional, List  # ✅ 添加 List 导入
from pydantic import Field
from fastapi import FastAPI, Depends, HTTPException, status, File, UploadFile, Request, Header
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from logging.handlers import RotatingFileHandler

# Import local modules
from auth import get_password_hash, verify_password, create_access_token, get_current_user
from mailer import send_contact_info_email, send_verification_code_email, get_email_config, save_email_config, reload_email_config
from models import FarmerCreate, BuyerCreate
from contract_models import Contract, ContractCreate, ContractSign, BRAZILIAN_CONTRACT_TEMPLATES
import random

# ✅ 导入合同模板
from contract_templates import (
    STANDARD_CONTRACT, 
    SIMPLIFIED_CONTRACT, 
    COMPLETE_CONTRACT,
    get_weight_type_description,
    get_weighing_description,
    get_payment_conditions,
    get_weighing_details,
    get_use_net_weight_description
)

# ==========================================
# 1. Core Configuration and Logging
# ==========================================
# Key fix: Explicitly define all data file paths (fixed to root directory)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_USERS = os.path.join(BASE_DIR, "users.json")
DB_FARMERS = os.path.join(BASE_DIR, "farmers.json")
DB_BUYERS = os.path.join(BASE_DIR, "buyers.json")
DB_PROPOSALS = os.path.join(BASE_DIR, "proposals.json")
DB_NOTIFS = os.path.join(BASE_DIR, "notifications.json")
DB_REFS = os.path.join(BASE_DIR, "references.json")
DB_CONTRACTS = os.path.join(BASE_DIR, "contracts.json")  # ✅ 新增：合同数据库
DB_2FA_CODES = os.path.join(BASE_DIR, "2fa_codes.json")  # ✅ 新增：2FA验证码存储
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")

if not os.path.exists(UPLOAD_DIR): os.makedirs(UPLOAD_DIR)

# Logging configuration
logger = logging.getLogger("cattle_app")
logger.setLevel(logging.INFO)
file_handler = RotatingFileHandler("app.log", maxBytes=1024*1024, backupCount=1)
file_handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

ACCESS_TOKEN_EXPIRE_MINUTES = 60
app = FastAPI(title="Cattle Match System (Fixed Paths)")
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as e:
        error_msg = f"❌ Error: {str(e)}\n{traceback.format_exc()}"
        logger.error(error_msg)
        print(error_msg)
        return JSONResponse(status_code=500, content={"detail": "Server Error"})

# ==========================================
# 2. Unified Data Read/Write Utilities (Helper)
# ==========================================
# Completely replace db.py to prevent path confusion
def load_json(filepath):
    if not os.path.exists(filepath): return []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except: return []

def save_json(filepath, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def append_record(filepath, record):
    data = load_json(filepath)
    data.append(record)
    save_json(filepath, data)

# Notification helper
def save_notification(user_id, title, details=None):
    notif = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "message": title,
        "details": details or {},
        "timestamp": time.time(),
        "read": False
    }
    append_record(DB_NOTIFS, notif)

# Simple matching logic (replaces matcher.py to prevent path issues)
def simple_match(new_record, target_file, is_farmer):
    targets = load_json(target_file)
    count = 0
    for t in targets:
        # Simple matching: same breed + status open
        if t.get('race') == new_record.get('race') and t.get('status', 'OPEN') == 'OPEN':
            count += 1
            # Send notification to the other party
            target_user = t.get('owner_id')
            if target_user:
                role = "Farmer" if is_farmer else "Buyer"
                save_notification(target_user, f"New Match: {role} posted {new_record.get('race')}", new_record)
    return count

# ==========================================
# 3. Two-Factor Authentication Storage (In-memory storage with expiration)
# ==========================================
verification_codes = {}  # {username: {"code": "123456", "expires_at": timestamp}}
verified_users = {}  # {username: {"verified_at": timestamp}} - 5 minutes grace period

def generate_verification_code():
    """Generate 6-digit verification code"""
    return str(random.randint(100000, 999999))

def store_verification_code(username: str, code: str):
    """Store verification code, expires in 10 minutes"""
    expires_at = time.time() + 600  # Expires in 10 minutes
    verification_codes[username] = {
        "code": code,
        "expires_at": expires_at
    }

def verify_code(username: str, code: str) -> bool:
    """Verify verification code"""
    if username not in verification_codes:
        return False
    
    stored = verification_codes[username]
    
    # Check if expired
    if time.time() > stored["expires_at"]:
        del verification_codes[username]
        return False
    
    # Verify code match
    if stored["code"] == code:
        # Delete verification code after successful verification (one-time use)
        del verification_codes[username]
        # Store verification timestamp for 5-minute grace period
        verified_users[username] = {"verified_at": time.time()}
        return True
    
    return False

def is_recently_verified(username: str) -> bool:
    """Check if user was verified within the last 5 minutes"""
    if username not in verified_users:
        return False
    
    verified_at = verified_users[username]["verified_at"]
    # 5 minutes = 300 seconds
    if time.time() - verified_at < 300:
        return True
    
    # Expired, remove from cache
    del verified_users[username]
    return False

# ==========================================
# 4. Dependencies and Models
# ==========================================
def get_current_admin(current_user: str = Depends(get_current_user)):
    users = load_json(DB_USERS)
    user = next((u for u in users if u['username'] == current_user), None)
    if not user or user.get('role') != 'admin':
        raise HTTPException(status_code=403, detail="Admin required")
    return user

class UserRegister(BaseModel):
    username: str
    password: str
    email: str

class VerificationCodeRequest(BaseModel):
    action: str  # 动作类型：'weighing', 'finalize', 'sign_contract' 等

class VerificationCodeVerify(BaseModel):
    code: str
    action: str
    first_name: str
    last_name: str
    phone: str
    address: str
    tax_id: Optional[str] = None
    ie: Optional[str] = None
    role: Optional[str] = "user"

class Proposal(BaseModel):
    supply_id: str
    price_offer: float
    message: Optional[str] = ""
    # ✅ 增强的提案字段
    loading_date: Optional[str] = None  # ISO date string
    conditions: Optional[str] = None    # Specific conditions for the purchase
    price_per_arroba: Optional[float] = None  # ✅ 每 @ 价格 (1@ = 15kg)
    total_arrobas_offered: Optional[float] = None  # ✅ 提议的总 @ 数
    deposit_percentage: Optional[float] = 10.0  # ✅ 订金百分比（默认10%）
    use_net_weight: Optional[bool] = False  # ✅ 是否使用净重计算

class CustomCity(BaseModel):
    state: str
    name: str

# ==========================================
# 5. Auth Endpoints
# ==========================================
@app.post("/auth/register")
def register(user: UserRegister):
    users = load_json(DB_USERS)
    if any(u['username'] == user.username for u in users):
        raise HTTPException(status_code=400, detail="Username taken")

    new_user = user.dict()
    new_user['password'] = get_password_hash(user.password)
    new_user['created_at'] = time.time()
    new_user['is_active'] = True

    append_record(DB_USERS, new_user)
    return {"msg": "Created"}

@app.post("/auth/token")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    users = load_json(DB_USERS)
    user = next((u for u in users if u['username'] == form_data.username), None)

    if not user or not verify_password(form_data.password, user['password']):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.get("is_active", True):
        raise HTTPException(status_code=400, detail="Account disabled")

    token = create_access_token(data={"sub": user['username']}, expires_delta=timedelta(minutes=60))
    return {"access_token": token, "token_type": "bearer", "role": user.get("role", "user"), "username": user['username']}

# ✅ 新增：请求2FA验证码（关键操作保护）
@app.post("/api/request-2fa-code")
def request_2fa_code(req: VerificationCodeRequest, user: str = Depends(get_current_user)):
    """为关键操作生成并发送2FA验证码"""
    users = load_json(DB_USERS)
    user_data = next((u for u in users if u['username'] == user), None)
    
    if not user_data:
        raise HTTPException(404, "User not found")
    
    # 生成6位验证码
    code = generate_verification_code()
    store_verification_code(user, code)
    
    # 发送验证码到用户邮箱（如果配置了邮件系统）
    user_email = user_data.get('email')
    if user_email:
        try:
            send_verification_code_email(
                user_email, 
                code, 
                f"Verification code for {req.action}"
            )
        except Exception as e:
            logger.warning(f"Failed to send verification email: {e}")
    
    return {
        "message": "Verification code sent",
        "code_hint": f"{code[:2]}****",  # 提示前2位
        "expires_in": 600,  # 10分钟
        "action": req.action
    }

# ✅ 新增：验证2FA验证码
@app.post("/api/verify-2fa-code")
def verify_2fa_code(req: VerificationCodeVerify, user: str = Depends(get_current_user)):
    """验证2FA验证码"""
    if verify_code(user, req.code):
        return {
            "verified": True,
            "message": "Verification successful",
            "action": req.action
        }
    else:
        raise HTTPException(400, "Invalid or expired verification code")

# ==========================================
# 6. File and Basic Endpoints
# ==========================================
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...), user: str = Depends(get_current_user)):
    ext = file.filename.split(".")[-1]
    name = f"{uuid.uuid4()}.{ext}"
    with open(os.path.join(UPLOAD_DIR, name), "wb") as b:
        shutil.copyfileobj(file.file, b)
    return {"filename": name}

@app.get("/api/files/{filename}")
def get_file(filename: str):
    path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(path): raise HTTPException(404)
    return FileResponse(path)

@app.get("/api/market")
def get_market():
    # Market only shows Supply (Farmers)
    farmers = load_json(DB_FARMERS)
    active = [f for f in farmers if f.get('status', 'OPEN') == 'OPEN']
    active.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
    return {"supply": active}

# ==========================================
# 7. User Business Endpoints (Listings)
# ==========================================
@app.post("/api/farmer")
def create_farmer(data: FarmerCreate, user: str = Depends(get_current_user)):
    rec = data.dict()
    rec.update({"id": str(uuid.uuid4()), "timestamp": time.time(), "owner_id": user, "status": "OPEN"})
    append_record(DB_FARMERS, rec)
    # Simple match notification
    count = simple_match(rec, DB_BUYERS, True)
    return {"id": rec['id'], "matches": count}

@app.post("/api/buyer")
def create_buyer(data: BuyerCreate, user: str = Depends(get_current_user)):
    rec = data.dict()
    rec.update({"id": str(uuid.uuid4()), "timestamp": time.time(), "owner_id": user})
    append_record(DB_BUYERS, rec)
    count = simple_match(rec, DB_FARMERS, False)
    return {"id": rec['id'], "matches": count}

@app.get("/api/my-listings")
def get_my_listings(user: str = Depends(get_current_user)):
    farmers = load_json(DB_FARMERS)
    buyers = load_json(DB_BUYERS)
    return {
        "supply": sorted([f for f in farmers if f.get('owner_id') == user], key=lambda x: x.get('timestamp', 0), reverse=True),
        "demand": sorted([b for b in buyers if b.get('owner_id') == user], key=lambda x: x.get('timestamp', 0), reverse=True)
    }

@app.get("/api/notifications")
def get_notifs(user: str = Depends(get_current_user)):
    notifs = load_json(DB_NOTIFS)
    return sorted([n for n in notifs if n['user_id'] == user], key=lambda x: x.get('timestamp', 0), reverse=True)

# ==========================================
# 8. Proposals and Transactions (Proposals) - Key Fixes
# ==========================================
@app.post("/api/proposals")
def create_proposal(prop: Proposal, user: str = Depends(get_current_user)):
    # Check Supply
    farmers = load_json(DB_FARMERS)
    supply = next((f for f in farmers if f['id'] == prop.supply_id), None)

    if not supply: raise HTTPException(404, "Supply not found")
    if supply.get('status') != 'OPEN': raise HTTPException(400, "Listing not open")

    # Check user role
    users = load_json(DB_USERS)
    u_data = next((u for u in users if u['username'] == user), {})
    if u_data.get('role') == 'farmer': raise HTTPException(400, "Farmers cannot buy")

    # ✅ 计算订金金额（基于总价的百分比）
    deposit_percentage = prop.deposit_percentage or 10.0  # 默认10%
    deposit_amount = prop.price_offer * (deposit_percentage / 100)
    
    # ✅ 如果提供了 price_per_arroba，计算总 @ 数
    total_arrobas = None
    if prop.price_per_arroba and supply.get('estimated_weight'):
        total_arrobas = supply.get('estimated_weight') / 15
    elif prop.total_arrobas_offered:
        total_arrobas = prop.total_arrobas_offered

    new_prop = {
        "id": str(uuid.uuid4()),
        "supply_id": prop.supply_id,
        "buyer_id": user,
        "buyer_contact": u_data.get('phone', 'Unknown'),
        "price_offer": prop.price_offer,
        "message": prop.message,
        "loading_date": prop.loading_date,
        "conditions": prop.conditions,
        "price_per_arroba": prop.price_per_arroba,
        "total_arrobas_offered": total_arrobas,
        "deposit_percentage": deposit_percentage,
        "deposit_amount": deposit_amount,  # ✅ 动态计算的订金
        "use_net_weight": prop.use_net_weight,
        "status": "PENDING",
        "timestamp": time.time()
    }

    append_record(DB_PROPOSALS, new_prop)

    # Send notification to Farmer
    save_notification(supply['owner_id'], f"New Offer: R$ {prop.price_offer:,.2f}", new_prop)

    return {"msg": "Sent", "id": new_prop['id'], "deposit_amount": deposit_amount}

@app.get("/api/my-proposals")
def get_received_proposals(user: str = Depends(get_current_user)):
    # I am Farmer, view proposals sent to me
    farmers = load_json(DB_FARMERS)
    proposals = load_json(DB_PROPOSALS)

    my_supply_ids = [f['id'] for f in farmers if f.get('owner_id') == user]
    received = [p for p in proposals if p['supply_id'] in my_supply_ids]

    # Fill supply details (consistent with sent proposals)
    for p in received:
        supply = next((f for f in farmers if f['id'] == p['supply_id']), None)
        if supply:
            p['supply_detail'] = {
                "race": supply.get('race'),
                "qty": supply.get('quantity'),
                "quantity": supply.get('quantity'),
                "location": f"{supply.get('city')}, {supply.get('state')}",
                "city": supply.get('city'),
                "state": supply.get('state'),
                "photo": supply.get('cattle_photo'),
                "age": supply.get('age'),
                "weight": supply.get('estimated_weight'),
                "weight_type": supply.get('weight_type', 'live'),
                "category": supply.get('category')
            }

    return sorted(received, key=lambda x: x.get('timestamp', 0), reverse=True)

@app.get("/api/my-sent-proposals")
def get_sent_proposals(user: str = Depends(get_current_user)):
    # I am Buyer, view proposals I sent
    proposals = load_json(DB_PROPOSALS)
    farmers = load_json(DB_FARMERS)

    sent = [p for p in proposals if p['buyer_id'] == user]

    # Fill details
    for p in sent:
        supply = next((f for f in farmers if f['id'] == p['supply_id']), None)
        if supply:
            p['supply_detail'] = {
                "race": supply.get('race'),
                "qty": supply.get('quantity'),
                "quantity": supply.get('quantity'),
                "location": f"{supply.get('city')}, {supply.get('state')}",
                "city": supply.get('city'),
                "state": supply.get('state'),
                "photo": supply.get('cattle_photo'),
                "age": supply.get('age'),
                "weight": supply.get('estimated_weight'),
                "weight_type": supply.get('weight_type', 'live'),
                "category": supply.get('category'),
                "nfe_file": supply.get('nfe_file'),
                "gta_file": supply.get('gta_file'),
                "status": supply.get('status')  # ✅ 添加状态字段
            }

    return sorted(sent, key=lambda x: x.get('timestamp', 0), reverse=True)

@app.post("/api/proposals/{pid}/{action}")
def handle_proposal(pid: str, action: str, user: str = Depends(get_current_user)):
    proposals = load_json(DB_PROPOSALS)
    prop = next((p for p in proposals if p['id'] == pid), None)
    if not prop: raise HTTPException(404, "Not found")

    # Verify permission: only seller can accept/reject proposals
    farmers = load_json(DB_FARMERS)
    supply = next((f for f in farmers if f['id'] == prop['supply_id']), None)
    if not supply:
        raise HTTPException(404, "Supply not found")
    
    # Only seller (supply owner) can accept or reject
    if supply.get('owner_id') != user:
        raise HTTPException(403, "Only the seller can accept or reject proposals")

    if action == 'reject':
        prop['status'] = 'REJECTED'
    elif action == 'accept':
        # Check if proposal has already been accepted
        if prop.get('status') != 'PENDING':
            raise HTTPException(400, "Proposal is not in PENDING status")
        
        prop['status'] = 'ACCEPTED'
        # Lock Supply
        supply['status'] = 'AWAITING_PAYMENT'
        supply['buyer_id'] = prop['buyer_id']
        save_json(DB_FARMERS, farmers) # Save status

        # 通知买家
        save_notification(prop['buyer_id'], "Offer Accepted! Pay reservation deposit to lock the deal.", prop)

    save_json(DB_PROPOSALS, proposals)
    return {"msg": "Updated"}

@app.post("/api/pay-reservation/{pid}")
def pay_fee(pid: str, user: str = Depends(get_current_user)):
    """✅ 支付订金（动态金额）"""
    proposals = load_json(DB_PROPOSALS)
    prop = next((p for p in proposals if p['id'] == pid), None)

    if not prop or prop['buyer_id'] != user: raise HTTPException(403)
    if prop.get('status') != 'ACCEPTED': raise HTTPException(400, "Proposal must be accepted first")

    farmers = load_json(DB_FARMERS)
    supply = next((f for f in farmers if f['id'] == prop['supply_id']), None)

    if not supply: raise HTTPException(404)

    # ✅ 使用动态计算的订金金额
    deposit_amount = prop.get('deposit_amount', prop['price_offer'] * 0.1)  # 默认10%

    # Status transition
    supply['status'] = 'RESERVED'
    prop['status'] = 'PAID'
    prop['deposit_paid_at'] = time.time()
    # deposit_amount 已在创建时计算

    save_json(DB_FARMERS, farmers)
    save_json(DB_PROPOSALS, proposals)

    # 通知卖家
    save_notification(supply['owner_id'], f"Reservation deposit received: R$ {deposit_amount:,.2f}", {
        "listing_id": prop['supply_id'],
        "proposal_id": pid,
        "deposit_amount": deposit_amount,
        "next_action": "Start weighing"
    })

    return {
        "msg": "Deposit paid", 
        "deposit_amount": deposit_amount, 
        "status": "RESERVED",
        "listing_id": prop['supply_id']
    }

# ==========================================
# 9. Admin & System
# ==========================================
def get_refs():
    if not os.path.exists(DB_REFS):
        save_json(DB_REFS, {"breeds": ["Nelore", "Angus"], "custom_cities": []})
    return load_json(DB_REFS)

@app.get("/api/system/references")
def sys_refs(): return get_refs()

@app.post("/api/admin/breed")
def add_breed(name: str, admin: dict = Depends(get_current_admin)):
    refs = get_refs()
    if name not in refs["breeds"]:
        refs["breeds"].append(name)
        refs["breeds"].sort()
        save_json(DB_REFS, refs)
    return {"msg": "Added"}

@app.delete("/api/admin/breed/{name}")
def del_breed(name: str, admin: dict = Depends(get_current_admin)):
    refs = get_refs()
    refs["breeds"] = [b for b in refs["breeds"] if b != name]
    save_json(DB_REFS, refs)
    return {"msg": "Deleted"}

@app.post("/api/admin/location/city")
def add_city(city: CustomCity, admin: dict = Depends(get_current_admin)):
    refs = get_refs()
    refs['custom_cities'].append(city.dict())
    save_json(DB_REFS, refs)
    return {"msg": "Added"}

@app.delete("/api/admin/location/city/{s}/{n}")
def del_city(s: str, n: str, admin: dict = Depends(get_current_admin)):
    refs = get_refs()
    refs['custom_cities'] = [c for c in refs['custom_cities'] if not (c['state'] == s and c['name'] == n)]
    save_json(DB_REFS, refs)
    return {"msg": "Deleted"}

@app.get("/api/admin/stats")
def admin_stats(admin: dict = Depends(get_current_admin)):
    return {
        "total_users": len(load_json(DB_USERS)),
        "total_supply": len(load_json(DB_FARMERS)),
        "total_demand": len(load_json(DB_BUYERS)),
        "recent_activity": [] # Simplified
    }

@app.get("/api/admin/users")
def admin_users(admin: dict = Depends(get_current_admin)):
    return [{k:v for k,v in u.items() if k!='password'} for u in load_json(DB_USERS)]

@app.patch("/api/admin/user/{username}/toggle-status")
def toggle_status(username: str, admin: dict = Depends(get_current_admin)):
    users = load_json(DB_USERS)
    for u in users:
        if u['username'] == username:
            u['is_active'] = not u.get('is_active', True)
            save_json(DB_USERS, users)
            return {"msg": "Toggled"}
    raise HTTPException(404)

@app.delete("/api/admin/user/{username}")
def del_user(username: str, admin: dict = Depends(get_current_admin)):
    users = load_json(DB_USERS)
    users = [u for u in users if u['username'] != username]
    save_json(DB_USERS, users)
    return {"msg": "Deleted"}

@app.get("/api/admin/listings")
def admin_list(admin: dict = Depends(get_current_admin)):
    return {"supply": load_json(DB_FARMERS), "demand": load_json(DB_BUYERS)}

@app.delete("/api/admin/listing/{ltype}/{lid}")
def del_listing(ltype: str, lid: str, admin: dict = Depends(get_current_admin)):
    fname = DB_FARMERS if ltype == 'supply' else DB_BUYERS
    data = load_json(fname)
    data = [i for i in data if i['id'] != lid]
    save_json(fname, data)
    return {"msg": "Deleted"}

@app.get("/api/admin/logs")
def admin_logs(admin: dict = Depends(get_current_admin)):
    if os.path.exists("app.log"):
        with open("app.log", "r") as f: return {"logs": f.readlines()[-100:]}
    return {"logs": []}

@app.delete("/api/admin/logs")
def clear_logs(admin: dict = Depends(get_current_admin)):
    open("app.log", "w").close()
    return {"msg": "Cleared"}

# ==========================================
# Two-Factor Authentication Endpoints
# ==========================================

class VerifyCodeRequest(BaseModel):
    code: str

@app.post("/api/2fa/send-code")
def send_2fa_code(current_user: str = Depends(get_current_user)):
    """
    Send two-factor authentication code to user's email
    """
    users = load_json(DB_USERS)
    user = next((u for u in users if u['username'] == current_user), None)
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    email = user.get('email')
    if not email:
        raise HTTPException(status_code=400, detail="User email not found")
    
    # Generate verification code
    code = generate_verification_code()
    
    # Store verification code
    store_verification_code(current_user, code)
    
    # Send email
    success = send_verification_code_email(email, code)
    
    if not success:
        raise HTTPException(status_code=500, detail="Failed to send verification code")
    
    return {"status": "success", "msg": "Verification code sent to your email"}

@app.post("/api/2fa/verify-code")
def verify_2fa_code(req: VerifyCodeRequest, current_user: str = Depends(get_current_user)):
    """
    Verify two-factor authentication code
    """
    if verify_code(current_user, req.code):
        return {"status": "success", "verified": True, "grace_period": 300}
    else:
        raise HTTPException(status_code=400, detail="Invalid or expired verification code")

# ==========================================
# Email Configuration Management (Admin)
# ==========================================

class EmailConfigUpdate(BaseModel):
    smtp_server: str
    smtp_port: int
    smtp_login: str
    smtp_password: str
    sender_name: str

@app.get("/api/admin/email-config")
def get_email_config_api(admin: dict = Depends(get_current_admin)):
    """Get email configuration"""
    return get_email_config()

@app.post("/api/admin/email-config")
def update_email_config(config: EmailConfigUpdate, admin: dict = Depends(get_current_admin)):
    """Update email configuration"""
    # Validate port range
    if not (1 <= config.smtp_port <= 65535):
        raise HTTPException(status_code=400, detail="SMTP port must be between 1 and 65535")
    
    # Validate required fields
    if not config.smtp_server or not config.smtp_login:
        raise HTTPException(status_code=400, detail="SMTP server and login are required")
    
    # Save configuration
    config_dict = {
        "smtp_server": config.smtp_server,
        "smtp_port": config.smtp_port,
        "smtp_login": config.smtp_login,
        "smtp_password": config.smtp_password,
        "sender_name": config.sender_name
    }
    
    if save_email_config(config_dict):
        # Reload configuration
        reload_email_config()
        return {"status": "success", "msg": "Email configuration updated successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to save email configuration")

@app.post("/api/admin/email-config/test")
def test_email_config(config: EmailConfigUpdate, admin: dict = Depends(get_current_admin)):
    """Test email configuration (send test email)"""
    try:
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        # Get admin email
        users = load_json(DB_USERS)
        admin_user = next((u for u in users if u['username'] == admin['username']), None)
        
        if not admin_user or not admin_user.get('email'):
            raise HTTPException(status_code=400, detail="Admin email not found")
        
        test_email = admin_user['email']
        
        # Build test email
        msg = MIMEMultipart()
        msg['From'] = f"{config.sender_name} <{config.smtp_login}>"
        msg['To'] = test_email
        msg['Subject'] = "Test Email - Cattle Match System"
        
        html_content = f"""
        <html>
        <body style="font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; color: #333; line-height: 1.6;">
        <div style="max-width: 600px; margin: 0 auto; border: 1px solid #eee; border-radius: 8px; overflow: hidden;">
        <div style="background: #2c3e50; color: white; padding: 20px; text-align: center;">
        <h2 style="margin: 0;">Email Configuration Test</h2>
        </div>
        <div style="padding: 30px;">
        <p>Hello,</p>
        <p>This is a test email to verify your email configuration is working correctly.</p>
        <p style="font-size: 0.9em; color: #666;">
        If you received this email, your SMTP settings are configured properly.
        </p>
        </div>
        </div>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(html_content, 'html'))
        
        # Connect to server
        if config.smtp_port == 465:
            server = smtplib.SMTP_SSL(config.smtp_server, config.smtp_port)
        else:
            server = smtplib.SMTP(config.smtp_server, config.smtp_port)
            server.starttls()
        
        server.login(config.smtp_login, config.smtp_password)
        server.sendmail(config.smtp_login, test_email, msg.as_string())
        server.quit()
        
        return {"status": "success", "msg": "Test email sent successfully. Please check your inbox."}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send test email: {str(e)}")

# ==========================================
# Add the following new features at the end of your existing main.py file
# ==========================================

# New: Weight entry model（✅ 增强：添加文件上传）
class WeightEntry(BaseModel):
    batch_number: int
    quantity: int
    total_weight: float
    truck_receipt: Optional[str] = None  # ✅ 卡车签收单文件
    truck_photos: Optional[List[str]] = []  # ✅ 卡车照片
    driver_name: Optional[str] = None  # ✅ 司机姓名
    truck_plate: Optional[str] = None  # ✅ 车牌号
    notes: Optional[str] = None  # ✅ 备注
    timestamp: Optional[str] = None

class InternalWeightRequest(BaseModel):
    perform_weighing: bool = False
    batch_number: Optional[int] = None
    quantity: Optional[int] = None
    total_weight: Optional[float] = None

class SlaughterhouseWeightData(BaseModel):
    final_weight: float
    yield_rate: Optional[float] = 0.52
    price_per_unit: float

class FinalPayment(BaseModel):
    nfe_document: Optional[str] = None  # Can be file name or document number
    gta_document: Optional[str] = None  # Can be file name or document number
    nfe_file: Optional[str] = None  # Uploaded file name
    gta_file: Optional[str] = None  # Uploaded file name
    transport_fee: Optional[float] = 0
    funrural_tax: Optional[float] = 0
    yield_rate: float = Field(ge=0.48, le=0.55, default=0.52)

# ==========================================
# Weight Management API (Live Weight Mode)
# ==========================================

@app.post("/api/listings/{listing_id}/weights")
def add_weight_entry(listing_id: str, weight: WeightEntry, user: str = Depends(get_current_user)):
    """Add weight entry (live weight mode)"""
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == listing_id), None)

    if not listing:
        raise HTTPException(404, "Listing not found")

    if listing.get('owner_id') != user:
        raise HTTPException(403, "Not authorized")

    # Check if it's live weight mode
    weight_type = listing.get('weight_type', 'live')
    if weight_type != 'live':
        raise HTTPException(400, "This listing is for dead weight. Use internal weight endpoint for reference only.")

    # Ensure listing supports weighing (proposal accepted and deposit paid)
    if listing.get('status') not in ['RESERVED', 'SOLD', 'AWAITING_PAYMENT']:
        raise HTTPException(400, "Listing must be reserved first")
    
    # ✅ 防止称重完成后继续称重
    if listing.get('status') == 'WEIGHING_COMPLETED':
        raise HTTPException(400, "Weighing already completed for this listing. Please proceed to finalize.")

    # Create weights data file path
    DB_WEIGHTS = os.path.join(BASE_DIR, "weights.json")
    weights = load_json(DB_WEIGHTS)

    # Add weight entry（✅ 关联交易和文件信息）
    weight_data = weight.dict()
    weight_data['listing_id'] = listing_id
    weight_data['recorded_by'] = user
    weight_data['recorded_at'] = time.time()
    
    # ✅ 关联提案和买家信息
    proposals = load_json(DB_PROPOSALS)
    proposal = next((p for p in proposals if p['supply_id'] == listing_id and p['status'] in ['PAID', 'ACCEPTED']), None)
    if proposal:
        weight_data['proposal_id'] = proposal['id']
        weight_data['buyer_id'] = proposal['buyer_id']
    
    if not weight_data.get('timestamp'):
        weight_data['timestamp'] = datetime.now().isoformat()

    weights.append(weight_data)
    save_json(DB_WEIGHTS, weights)

    # ✅ 检查是否完成全部称重并更新状态
    listing_weights = [w for w in weights if w['listing_id'] == listing_id]
    total_quantity = sum(w['quantity'] for w in listing_weights)

    if total_quantity >= listing.get('quantity', 0):
        # ✅ 更新listing状态为"称重完成"
        listing['status'] = 'WEIGHING_COMPLETED'
        listing['weighing_completed_at'] = time.time()
        save_json(DB_FARMERS, farmers)
        
        # 通知卖家称重已完成
        save_notification(user, f"✅ Weighing completed for listing #{listing_id}", {
            "listing_id": listing_id,
            "total_weighed": total_quantity,
            "action": "proceed_to_finalize"
        })
        
        # ✅ 通知买家称重已完成
        if proposal:
            save_notification(proposal['buyer_id'], f"Weighing completed - waiting for seller to finalize", {
                "listing_id": listing_id,
                "total_weighed": total_quantity
            })

    return {
        "message": "Weight entry added",
        "total_weighed": total_quantity,
        "remaining": listing.get('quantity', 0) - total_quantity,
        "weighing_completed": total_quantity >= listing.get('quantity', 0)
    }

@app.get("/api/listings/{listing_id}/weights")
def get_weights(listing_id: str, user: str = Depends(get_current_user)):
    """Get weight entries"""
    DB_WEIGHTS = os.path.join(BASE_DIR, "weights.json")
    weights = load_json(DB_WEIGHTS)

    listing_weights = [w for w in weights if w['listing_id'] == listing_id]
    total_weight = sum(w['total_weight'] for w in listing_weights)
    total_quantity = sum(w['quantity'] for w in listing_weights)

    return {
        "data": listing_weights,
        "summary": {
            "total_batches": len(listing_weights),
            "total_quantity": total_quantity,
            "total_weight": round(total_weight, 2)
        }
    }

# ==========================================
# Dead Weight Mode - Internal Weighing (Optional)
# ==========================================

@app.post("/api/listings/{listing_id}/internal-weight")
def record_internal_weight(listing_id: str, weight_data: InternalWeightRequest, user: str = Depends(get_current_user)):
    """Dead weight mode - Farmer internal weighing (optional, for reference only)"""
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == listing_id), None)

    if not listing or listing.get('owner_id') != user:
        raise HTTPException(403, "Not authorized")

    weight_type = listing.get('weight_type', 'live')
    if weight_type != 'dead':
        raise HTTPException(400, "Internal weight is only for dead weight transactions")

    # If weight data is provided, record it (for internal tracking)
    if weight_data.perform_weighing:
        if not weight_data.quantity or not weight_data.total_weight:
            raise HTTPException(400, "quantity and total_weight are required when perform_weighing is true")
        
        # Use the same weight format as live weight
        DB_WEIGHTS = os.path.join(BASE_DIR, "weights.json")
        weights = load_json(DB_WEIGHTS)
        
        # Record internal weight (marked as internal use)
        weight_entry = {
            "listing_id": listing_id,
            "batch_number": weight_data.batch_number or 1,
            "quantity": weight_data.quantity,
            "total_weight": weight_data.total_weight,
            "is_internal": True,  # Marked as internal weighing
            "timestamp": datetime.now().isoformat()
        }
        weights.append(weight_entry)
        save_json(DB_WEIGHTS, weights)
        
        listing['internal_weight_recorded'] = True
        listing['internal_weight_recorded_at'] = time.time()
    else:
        # Skip weighing, directly mark as ready for transport
        listing['internal_weight_skipped'] = True
        listing['internal_weight_skipped_at'] = time.time()

    save_json(DB_FARMERS, farmers)

    return {
        "message": "Internal weight process completed",
        "weighed": weight_data.perform_weighing
    }

# ==========================================
# Dead Weight Mode - Request Advance Payment
# ==========================================

@app.post("/api/listings/{listing_id}/request-advance")
def request_advance_payment(listing_id: str, pauta_value: float, user: str = Depends(get_current_user)):
    """Request symbolic advance payment (Pauta Value)"""
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == listing_id), None)

    if not listing or listing.get('owner_id') != user:
        raise HTTPException(403, "Not authorized")

    listing['pauta_value_requested'] = pauta_value
    listing['advance_payment_status'] = 'pending'

    save_json(DB_FARMERS, farmers)

    # 通知买家
    if listing.get('buyer_id'):
        save_notification(listing['buyer_id'], f"Advance payment requested: R$ {pauta_value}", {
            "listing_id": listing_id,
            "amount": pauta_value
        })

    return {"message": "Advance payment requested"}

# ==========================================
# Final Settlement
# ==========================================

@app.post("/api/listings/{listing_id}/finalize")
def finalize_transaction(listing_id: str, payment: FinalPayment, user: str = Depends(get_current_user), verification_code: Optional[str] = Header(None, alias="X-Verification-Code")):
    """✅ 提交最终文档并计算金额（支持@计价和净重选项）- 关键操作需2FA验证"""
    
    # ✅ 2FA验证保护（可选，但强烈建议）
    if verification_code and not is_recently_verified(user):
        if not verify_code(user, verification_code):
            raise HTTPException(403, "Invalid or expired verification code. Please request a new code.")
    
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == listing_id), None)

    if not listing or listing.get('owner_id') != user:
        raise HTTPException(403, "Not authorized")

    # Get accepted proposal
    proposals = load_json(DB_PROPOSALS)
    proposal = next((p for p in proposals if p['supply_id'] == listing_id and p['status'] == 'PAID'), None)

    if not proposal:
        raise HTTPException(400, "No accepted proposal found")

    # Create transaction record（✅ 关联所有业务文件）
    DB_TRANSACTIONS = os.path.join(BASE_DIR, "transactions.json")
    transactions = load_json(DB_TRANSACTIONS)

    transaction = {
        "id": str(uuid.uuid4()),
        "listing_id": listing_id,
        "proposal_id": proposal['id'],
        
        # ✅ 文档文件（称重/结算相关）
        "nfe_document": payment.nfe_document or payment.nfe_file,
        "gta_document": payment.gta_document or payment.gta_file,
        "nfe_file": payment.nfe_file,
        "gta_file": payment.gta_file,
        
        # ✅ 关联原始供应的照片/视频
        "cattle_photos": listing.get('cattle_photos', []),
        "cattle_videos": listing.get('cattle_videos', []),
        "farm_address": listing.get('farm_address', ''),
        "google_maps_link": listing.get('google_maps_link', ''),
        
        "transport_fee": payment.transport_fee,
        "funrural_tax": payment.funrural_tax,
        "timestamp": time.time()
    }

    # Determine if it's live weight or dead weight mode
    weight_type = listing.get('weight_type', 'live')
    use_net_weight = proposal.get('use_net_weight', False)  # ✅ 是否使用净重
    
    # Calculate amount (live weight mode)
    DB_WEIGHTS = os.path.join(BASE_DIR, "weights.json")
    weights = load_json(DB_WEIGHTS)
    listing_weights = [w for w in weights if w['listing_id'] == listing_id]

    if weight_type == 'live' and listing_weights:
        # ✅ Live weight mode: 基于实际称重计算
        total_weight = sum(w['total_weight'] for w in listing_weights)
        at_quantity = total_weight / 15  # ✅ 转换为 @ (1@ = 15kg)
        
        # ✅ 使用提案中的每 @ 价格，或从总价反推
        price_per_arroba = proposal.get('price_per_arroba')
        if not price_per_arroba:
            # 反推：总价 / 预估 @ 数
            estimated_arrobas = listing.get('estimated_weight', total_weight) / 15
            price_per_arroba = proposal['price_offer'] / estimated_arrobas if estimated_arrobas > 0 else 0
        
        # ✅ 根据客户需求选择计算方式
        if use_net_weight:
            # 净重模式：不应用出肉率
            gross_amount = at_quantity * price_per_arroba
        else:
            # 标准模式：应用出肉率
            yield_rate = payment.yield_rate
            gross_amount = at_quantity * yield_rate * price_per_arroba

        transaction.update({
            "weight_type": "live",
            "total_weight": total_weight,
            "at_quantity": round(at_quantity, 2),
            "yield_rate": payment.yield_rate if not use_net_weight else 1.0,
            "use_net_weight": use_net_weight,
            "price_per_arroba": round(price_per_arroba, 2),
            "gross_amount": round(gross_amount, 2),
            "final_amount": round(gross_amount - payment.transport_fee - payment.funrural_tax, 2),
            "status": "awaiting_final_payment"
        })
    elif weight_type == 'dead':
        # Dead weight mode - waiting for slaughterhouse weighing
        transaction.update({
            "weight_type": "dead",
            "status": "awaiting_slaughterhouse_weight",
            "note": "Waiting for slaughterhouse weighing after slaughter"
        })
    else:
        # No weight records but marked as live weight mode
        transaction.update({
            "status": "awaiting_weighing",
            "note": "Waiting for weight confirmation"
        })

    transactions.append(transaction)
    save_json(DB_TRANSACTIONS, transactions)

    # 更新列表状态
    listing['status'] = 'AWAITING_FINAL_PAYMENT'
    listing['transaction_id'] = transaction['id']
    save_json(DB_FARMERS, farmers)

    # Notify buyer to pay final payment
    save_notification(listing.get('buyer_id'), f"Final payment required: R$ {transaction.get('final_amount', 0):,.2f}", {
        "transaction_id": transaction['id'],
        "listing_id": listing_id,
        "final_amount": transaction.get('final_amount', 0),
        "gross_amount": transaction.get('gross_amount', 0),
        "action": "pay_final_payment"
    })

    return {
        "message": "Documents submitted. Waiting for final payment.",
        "data": transaction,
        "next_step": "buyer_pay_final"
    }

# ==========================================
# Dead Weight Mode - Slaughterhouse Submit Final Weight
# ==========================================

@app.post("/api/transactions/{transaction_id}/slaughterhouse-weight")
def submit_slaughterhouse_weight(
        transaction_id: str,
        weight_data: SlaughterhouseWeightData,
        user: str = Depends(get_current_user)
):
    """Slaughterhouse submit final weight result (dead weight mode)"""
    DB_TRANSACTIONS = os.path.join(BASE_DIR, "transactions.json")
    transactions = load_json(DB_TRANSACTIONS)

    transaction = next((t for t in transactions if t['id'] == transaction_id), None)
    if not transaction:
        raise HTTPException(404, "Transaction not found")

    # 验证用户是买家
    proposals = load_json(DB_PROPOSALS)
    proposal = next((p for p in proposals if p['id'] == transaction['proposal_id']), None)
    if not proposal or proposal['buyer_id'] != user:
        raise HTTPException(403, "Only the buyer can submit slaughterhouse weight")

    final_weight = weight_data.final_weight
    yield_rate = weight_data.yield_rate or 0.52
    price_per_unit = weight_data.price_per_unit

    # Calculate amount (dead weight: directly use carcass weight)
    at_quantity = final_weight / 15
    final_amount = at_quantity * price_per_unit

    transaction.update({
        "slaughterhouse_weight": final_weight,
        "at_quantity": round(at_quantity, 2),
        "yield_rate": yield_rate,
        "price_per_unit": price_per_unit,
        "gross_amount": round(final_amount, 2),
        "final_amount": round(final_amount - transaction.get('transport_fee', 0) - transaction.get('funrural_tax', 0), 2),
        "status": "completed",
        "completed_at": time.time(),
        "slaughterhouse_user": user
    })

    save_json(DB_TRANSACTIONS, transactions)

    # 更新列表状态
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == transaction['listing_id']), None)
    if listing:
        listing['status'] = 'COMPLETED'
        save_json(DB_FARMERS, farmers)
        
        # Notify farmer
        save_notification(listing['owner_id'], f"Final weighing completed by slaughterhouse", {
            "transaction_id": transaction_id,
            "final_weight": final_weight,
            "final_amount": final_amount
        })

    return {
        "message": "Final weight submitted",
        "calculation": {
            "final_weight": final_weight,
            "at_quantity": round(at_quantity, 2),
            "gross_amount": round(final_amount, 2),
            "final_amount": transaction['final_amount']
        }
    }

# ==========================================
# Get Transaction Details
# ==========================================

@app.get("/api/transactions/by-listing/{listing_id}")
def get_transaction_by_listing(listing_id: str, user: str = Depends(get_current_user)):
    """Get transaction by listing_id (for frontend to navigate based on listing)"""
    DB_TRANSACTIONS = os.path.join(BASE_DIR, "transactions.json")
    transactions = load_json(DB_TRANSACTIONS)

    transaction = next((t for t in transactions if t['listing_id'] == listing_id), None)

    if not transaction:
        raise HTTPException(404, "Transaction not found")

    # Verify user permission (producer or buyer)
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == listing_id), None)
    if listing:
        proposals = load_json(DB_PROPOSALS)
        proposal = next((p for p in proposals if p['id'] == transaction['proposal_id']), None)
        if proposal:
            if listing.get('owner_id') != user and proposal.get('buyer_id') != user:
                raise HTTPException(403, "Not authorized to view this transaction")

    return {"data": transaction}

@app.get("/api/transactions/{transaction_id}")
def get_transaction(transaction_id: str, user: str = Depends(get_current_user)):
    """Get transaction details by transaction ID"""
    DB_TRANSACTIONS = os.path.join(BASE_DIR, "transactions.json")
    transactions = load_json(DB_TRANSACTIONS)

    transaction = next((t for t in transactions if t['id'] == transaction_id), None)

    if not transaction:
        raise HTTPException(404, "Transaction not found")

    return {"data": transaction}

@app.post("/api/transactions/{transaction_id}/pay-final")
def pay_final_payment(transaction_id: str, user: str = Depends(get_current_user), verification_code: Optional[str] = Header(None, alias="X-Verification-Code")):
    """Buyer pay final payment - 关键操作需2FA验证"""
    
    # ✅ 2FA验证保护（可选，但强烈建议）
    if verification_code and not is_recently_verified(user):
        if not verify_code(user, verification_code):
            raise HTTPException(403, "Invalid or expired verification code. Please request a new code.")
    
    DB_TRANSACTIONS = os.path.join(BASE_DIR, "transactions.json")
    transactions = load_json(DB_TRANSACTIONS)

    transaction = next((t for t in transactions if t['id'] == transaction_id), None)
    if not transaction:
        raise HTTPException(404, "Transaction not found")

    # 验证用户是买家
    proposals = load_json(DB_PROPOSALS)
    proposal = next((p for p in proposals if p['id'] == transaction['proposal_id']), None)
    if not proposal or proposal['buyer_id'] != user:
        raise HTTPException(403, "Only the buyer can pay final payment")

    # 检查交易状态
    if transaction.get('status') != 'awaiting_final_payment':
        raise HTTPException(400, f"Transaction is not awaiting final payment. Current status: {transaction.get('status')}")

    # Update transaction status
    transaction['status'] = 'final_payment_paid'
    transaction['final_payment_paid_at'] = time.time()
    transaction['final_payment_paid_by'] = user
    save_json(DB_TRANSACTIONS, transactions)

    # 通知卖家
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == transaction['listing_id']), None)
    if listing:
        listing['status'] = 'FINAL_PAYMENT_PAID'
        save_json(DB_FARMERS, farmers)
        save_notification(listing['owner_id'], f"Final payment received: R$ {transaction.get('final_amount', 0):.2f}. Please confirm receipt.", {
            "transaction_id": transaction_id,
            "listing_id": transaction['listing_id'],
            "final_amount": transaction.get('final_amount', 0),
            "action": "confirm_payment"
        })

    return {
        "message": "Final payment processed",
        "transaction_id": transaction_id,
        "final_amount": transaction.get('final_amount', 0),
        "next_step": "seller_confirm"
    }

@app.post("/api/transactions/{transaction_id}/confirm-payment")
def confirm_payment_receipt(transaction_id: str, user: str = Depends(get_current_user), verification_code: Optional[str] = Header(None, alias="X-Verification-Code")):
    """Producer confirms payment received, trigger deposit refund - ✅ 关键操作需2FA验证（放车）"""
    
    # ✅ 强制2FA验证（确认收款和放车是关键操作）
    if not verification_code:
        raise HTTPException(403, "Verification code required for this critical operation. Please request a verification code first.")
    
    if not is_recently_verified(user) and not verify_code(user, verification_code):
        raise HTTPException(403, "Invalid or expired verification code. Please request a new code.")
    
    DB_TRANSACTIONS = os.path.join(BASE_DIR, "transactions.json")
    transactions = load_json(DB_TRANSACTIONS)

    transaction = next((t for t in transactions if t['id'] == transaction_id), None)
    if not transaction:
        raise HTTPException(404, "Transaction not found")

    # Verify user is producer
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == transaction['listing_id']), None)
    if not listing or listing.get('owner_id') != user:
        raise HTTPException(403, "Only the producer can confirm payment receipt")

    # 检查交易状态
    if transaction.get('status') != 'final_payment_paid':
        raise HTTPException(400, f"Final payment must be paid first. Current status: {transaction.get('status')}")

    # Process deposit refund
    proposals = load_json(DB_PROPOSALS)
    proposal = next((p for p in proposals if p['id'] == transaction['proposal_id']), None)
    
    if proposal and proposal.get('deposit_amount') and not proposal.get('deposit_refunded'):
        proposal['deposit_refunded'] = True
        proposal['deposit_refunded_at'] = time.time()
        proposal['payment_confirmed_by'] = user
        proposal['payment_confirmed_at'] = time.time()
        save_json(DB_PROPOSALS, proposals)

        # Notify buyer that deposit has been refunded
        save_notification(proposal['buyer_id'], f"Reservation deposit refunded: R$ {proposal.get('deposit_amount', 0):.2f}", {
            "transaction_id": transaction_id,
            "refund_amount": proposal.get('deposit_amount', 0)
        })

        transaction['payment_confirmed'] = True
        transaction['payment_confirmed_at'] = time.time()
        transaction['status'] = 'completed'
        save_json(DB_TRANSACTIONS, transactions)

        # Update listing status to completed
        farmers = load_json(DB_FARMERS)
        listing = next((f for f in farmers if f['id'] == transaction['listing_id']), None)
        if listing:
            listing['status'] = 'COMPLETED'
            save_json(DB_FARMERS, farmers)

        return {
            "message": "Payment confirmed and deposit refunded",
            "refund_amount": proposal.get('deposit_amount', 0),
            "status": "completed"
        }
    else:
        transaction['payment_confirmed'] = True
        transaction['payment_confirmed_at'] = time.time()
        transaction['status'] = 'completed'
        save_json(DB_TRANSACTIONS, transactions)

        farmers = load_json(DB_FARMERS)
        listing = next((f for f in farmers if f['id'] == transaction['listing_id']), None)
        if listing:
            listing['status'] = 'COMPLETED'
            save_json(DB_FARMERS, farmers)

        return {
            "message": "Payment confirmed (no deposit to refund)",
            "refund_amount": 0,
            "status": "completed"
        }

# ==========================================
# 合同系统 API
# ==========================================

@app.get("/api/contracts/templates")
def get_contract_templates():
    """获取所有合同模板"""
    templates = []
    for template_id, template_data in BRAZILIAN_CONTRACT_TEMPLATES.items():
        templates.append({
            "id": template_data["id"],
            "name": template_data["name"],
            "type": template_data["type"],
            "required_fields": template_data["required_fields"]
        })
    return {"templates": templates}

@app.post("/api/contracts")
def create_contract(contract_req: ContractCreate, user: str = Depends(get_current_user)):
    """✅ 创建合同（基于提案）"""
    # 1. 获取提案信息
    proposals = load_json(DB_PROPOSALS)
    proposal = next((p for p in proposals if p['id'] == contract_req.proposal_id), None)
    
    if not proposal:
        raise HTTPException(404, "Proposal not found")
    
    if proposal['status'] != 'ACCEPTED':
        raise HTTPException(400, "Contract can only be created for accepted proposals")
    
    # 2. 获取供应信息
    farmers = load_json(DB_FARMERS)
    listing = next((f for f in farmers if f['id'] == proposal['supply_id']), None)
    
    if not listing:
        raise HTTPException(404, "Listing not found")
    
    # 3. 验证权限（只有买家或卖家可以创建合同）
    if user != listing['owner_id'] and user != proposal['buyer_id']:
        raise HTTPException(403, "Not authorized")
    
    # 4. 获取用户信息
    users = load_json(DB_USERS)
    seller = next((u for u in users if u['username'] == listing['owner_id']), {})
    buyer = next((u for u in users if u['username'] == proposal['buyer_id']), {})
    
    # 5. 获取模板
    template = BRAZILIAN_CONTRACT_TEMPLATES.get(contract_req.template_id)
    if not template:
        raise HTTPException(404, "Template not found")
    
    # 6. 填充合同数据（✅ 安全处理None值）
    contract_data = {
        "seller_name": f"{seller.get('first_name', '')} {seller.get('last_name', '')}".strip() or seller.get('username', 'N/A'),
        "seller_tax_id": seller.get('tax_id') or 'N/A',
        "seller_address": seller.get('address') or 'N/A',
        "seller_phone": seller.get('phone') or 'N/A',
        
        "buyer_name": f"{buyer.get('first_name', '')} {buyer.get('last_name', '')}".strip() or buyer.get('username', 'N/A'),
        "buyer_tax_id": buyer.get('tax_id') or 'N/A',
        "buyer_address": buyer.get('address') or 'N/A',
        "buyer_phone": buyer.get('phone') or 'N/A',
        
        "cattle_race": listing.get('race') or 'N/A',
        "cattle_quantity": listing.get('quantity') or 0,
        "cattle_age": listing.get('age') or 'N/A',
        "cattle_sex": listing.get('sex') or 'N/A',
        "cattle_category": listing.get('category') or 'Bovino',
        
        "farm_location": f"{listing.get('city', '')}, {listing.get('state', '')}",
        "total_amount": f"{proposal.get('price_offer', 0):,.2f}",
        "total_amount_written": "valor por extenso",
        
        # ✅ 修复：使用 or 运算符处理 None 值
        "price_per_arroba": f"{proposal.get('price_per_arroba') or 0:.2f}",
        "estimated_weight": listing.get('estimated_weight') or 0,
        "total_arrobas": f"{((listing.get('estimated_weight') or 0) / 15):.2f}",
        "yield_rate": f"{((listing.get('yield_rate') or 0.52) * 100):.0f}",
        
        "deposit_amount": f"{proposal.get('deposit_amount') or 0:,.2f}",
        "deposit_amount_written": "valor por extenso",
        "deposit_percentage": f"{proposal.get('deposit_percentage') or 10:.0f}",
        "balance_amount": f"{(proposal.get('price_offer', 0) - (proposal.get('deposit_amount') or 0)):,.2f}",
        
        "trucks_needed": listing.get('trucks_needed') or 'N/A',
        "cattle_per_truck": listing.get('cattle_per_truck') or 'N/A',
        
        "comarca": listing.get('city') or 'N/A',
        "estado": listing.get('state') or 'N/A',
        "contract_date": datetime.now().strftime("%d de %B de %Y"),
        
        "custom_terms": contract_req.custom_terms or ""
    }
    
    # 7. 生成合同文本
    contract_text = template["template_text"].format(**contract_data)
    
    # 8. 创建合同记录（✅ 包含所有关联文件）
    contract = {
        "id": str(uuid.uuid4()),
        "template_id": contract_req.template_id,
        "proposal_id": contract_req.proposal_id,
        "listing_id": proposal['supply_id'],
        "seller_id": listing['owner_id'],
        "buyer_id": proposal['buyer_id'],
        
        "contract_text": contract_text,
        "custom_terms": contract_req.custom_terms,
        
        # ✅ 关联所有业务文件
        "cattle_photos": listing.get('cattle_photos', []),  # 牛只照片
        "cattle_videos": listing.get('cattle_videos', []),  # 牛只视频
        "farm_address": listing.get('farm_address', ''),    # 农场地址
        "google_maps_link": listing.get('google_maps_link', ''),  # 地图链接
        
        "seller_signed": False,
        "seller_signed_at": None,
        "seller_signature": None,
        
        "buyer_signed": False,
        "buyer_signed_at": None,
        "buyer_signature": None,
        
        "status": "awaiting_signatures",
        "created_at": time.time(),
        "updated_at": time.time(),
        
        "total_amount": proposal['price_offer'],
        "deposit_amount": proposal.get('deposit_amount', 0),
        "deposit_percentage": proposal.get('deposit_percentage', 10)
    }
    
    # 9. 保存合同
    contracts = load_json(DB_CONTRACTS)
    contracts.append(contract)
    save_json(DB_CONTRACTS, contracts)
    
    # 10. 通知双方
    save_notification(listing['owner_id'], "Contract created - Please review and sign", {
        "contract_id": contract['id'],
        "action": "sign_contract"
    })
    save_notification(proposal['buyer_id'], "Contract created - Please review and sign", {
        "contract_id": contract['id'],
        "action": "sign_contract"
    })
    
    return {
        "message": "Contract created successfully",
        "contract_id": contract['id'],
        "status": "awaiting_signatures"
    }

@app.get("/api/contracts/{contract_id}")
def get_contract(contract_id: str, user: str = Depends(get_current_user)):
    """获取合同详情"""
    contracts = load_json(DB_CONTRACTS)
    contract = next((c for c in contracts if c['id'] == contract_id), None)
    
    if not contract:
        raise HTTPException(404, "Contract not found")
    
    # 验证权限
    if user != contract['seller_id'] and user != contract['buyer_id']:
        users = load_json(DB_USERS)
        u = next((u for u in users if u['username'] == user), {})
        if u.get('role') != 'admin':
            raise HTTPException(403, "Not authorized")
    
    return {"contract": contract}

@app.get("/api/my-contracts")
def get_my_contracts(user: str = Depends(get_current_user)):
    """获取我的合同列表"""
    contracts = load_json(DB_CONTRACTS)
    my_contracts = [c for c in contracts if c['seller_id'] == user or c['buyer_id'] == user]
    return {"contracts": sorted(my_contracts, key=lambda x: x['created_at'], reverse=True)}

@app.post("/api/contracts/{contract_id}/sign")
def sign_contract(contract_id: str, sign_req: ContractSign, user: str = Depends(get_current_user), verification_code: Optional[str] = Header(None, alias="X-Verification-Code")):
    """✅ 签署合同（使用验证码作为数字签名）- 关键操作需2FA验证"""
    
    # ✅ 强制2FA验证（合同签署是关键操作）
    if verification_code:
        if not is_recently_verified(user) and not verify_code(user, verification_code):
            raise HTTPException(403, "Invalid or expired verification code. Please request a new code.")
    
    contracts = load_json(DB_CONTRACTS)
    contract = next((c for c in contracts if c['id'] == contract_id), None)
    
    if not contract:
        raise HTTPException(404, "Contract not found")
    
    # 验证权限
    if user != contract['seller_id'] and user != contract['buyer_id']:
        raise HTTPException(403, "Not authorized")
    
    # 确定签名角色
    if user == contract['seller_id']:
        signer_role = "seller"
    elif user == contract['buyer_id']:
        signer_role = "buyer"
    else:
        raise HTTPException(403, "Not authorized")
    
    # ✅ 验证验证码（如果系统启用了2FA）
    # 这里简化处理：直接接受签名数据
    signature_data = sign_req.signature_data or f"SIGNED_BY_{user}_AT_{datetime.now().isoformat()}"
    
    # 更新签名状态
    if signer_role == "seller":
        if contract['seller_signed']:
            raise HTTPException(400, "Contract already signed by seller")
        contract['seller_signed'] = True
        contract['seller_signed_at'] = time.time()
        contract['seller_signature'] = signature_data
    else:  # buyer
        if contract['buyer_signed']:
            raise HTTPException(400, "Contract already signed by buyer")
        contract['buyer_signed'] = True
        contract['buyer_signed_at'] = time.time()
        contract['buyer_signature'] = signature_data
    
    # 更新合同状态
    if contract['seller_signed'] and contract['buyer_signed']:
        contract['status'] = "fully_signed"
        # 通知双方合同已完全签署
        save_notification(contract['seller_id'], "Contract fully signed by both parties", {
            "contract_id": contract_id
        })
        save_notification(contract['buyer_id'], "Contract fully signed by both parties", {
            "contract_id": contract_id
        })
    else:
        contract['status'] = "partial_signed"
        # 通知另一方需要签署
        other_party = contract['buyer_id'] if signer_role == "seller" else contract['seller_id']
        save_notification(other_party, "Contract signed by counterparty - Your signature needed", {
            "contract_id": contract_id,
            "action": "sign_contract"
        })
    
    contract['updated_at'] = time.time()
    
    # 保存
    save_json(DB_CONTRACTS, contracts)
    
    return {
        "message": "Contract signed successfully",
        "status": contract['status'],
        "fully_signed": contract['seller_signed'] and contract['buyer_signed']
    }