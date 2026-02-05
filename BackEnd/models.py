from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

# Farmer: must be precise to city
class FarmerCreate(BaseModel):
    race: str
    age: int
    sex: str
    quantity: int
    state: str       # e.g. "PA"
    city: str        # e.g. "Santarém"
    contact: str
    
    # ✅ 新增：核心业务字段
    category: Optional[str] = None  # e.g., "Beef Cattle", "Dairy Cattle"
    estimated_weight: Optional[float] = None  # Estimated total weight in kg
    weight_per_head: Optional[float] = None  # ✅ 每头平均重量（单只牛）
    availability_start: Optional[str] = None  # ISO date string
    availability_end: Optional[str] = None    # ISO date string
    weight_type: Optional[str] = "live"  # "live" or "dead" (carcass weight)
    
    # ✅ 新增：@ (Arroba) 定价
    price_per_arroba: Optional[float] = None  # 每 @ 价格 (1@ = 15kg)
    total_arrobas: Optional[float] = None  # 总 @ 数量（自动计算）
    
    # ✅ 新增：多媒体
    cattle_photo: Optional[str] = None  # 主照片
    cattle_photos: Optional[List[str]] = []  # ✅ 多张照片
    cattle_videos: Optional[List[str]] = []  # ✅ 视频
    
    # ✅ 新增：详细地址和地图
    farm_address: Optional[str] = None  # ✅ 牧场详细地址
    google_maps_link: Optional[str] = None  # ✅ Google Maps 链接
    coordinates: Optional[dict] = None  # ✅ {"lat": -3.4653, "lng": -62.2159}
    
    # ✅ 新增：屠宰场需求字段
    trucks_needed: Optional[int] = None  # ✅ 需要多少车
    cattle_per_truck: Optional[int] = None  # ✅ 每车装多少头
    
    # ✅ 胴体出肉率（可选，默认52%）
    yield_rate: Optional[float] = 0.52  # 48%-55%
    use_net_weight: Optional[bool] = False  # ✅ 是否使用净重计算（客户自定义）
    
    # Legacy fields
    nfe_file: Optional[str] = None
    gta_file: Optional[str] = None
    negotiable_date: Optional[str] = None  # Legacy field for backward compatibility

class Farmer(FarmerCreate):
    id: str
    timestamp: float
    owner_id: Optional[str] = None

# Helper model: Buyer's target region
class TargetRegion(BaseModel):
    state: str       # "PA"
    city: str        # "Santarém" or "ANY" (represents entire state)

# Buyer: location becomes target region list
class BuyerCreate(BaseModel):
    targets: List[TargetRegion] # Core change: no longer a simple string list
    race: str
    ageMin: Optional[int] = 0
    ageMax: Optional[int] = 100
    sex: str
    quantity: int
    contact: str
    
    # ✅ 新增：买家定价需求
    max_price_per_arroba: Optional[float] = None  # 最高愿意支付的每 @ 价格
    preferred_weight_type: Optional[str] = "live"  # "live" or "dead"

class Buyer(BuyerCreate):
    id: str
    timestamp: float
    owner_id: Optional[str] = None