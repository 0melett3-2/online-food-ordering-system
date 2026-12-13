"""Dữ liệu mẫu: 3 nhà hàng, mỗi nhà hàng 5 món. Chỉ chèn khi bảng restaurants còn rỗng."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MenuItem, Restaurant

logger = logging.getLogger(__name__)

SEED_DATA = [
    {
        "name": "Phở Việt",
        "address": "12 Nguyễn Huệ, Quận 1, TP.HCM",
        "phone": "028 3822 0101",
        "items": [
            ("Phở tái", "Phở bò tái nạm, nước dùng hầm xương 12 tiếng", 55000),
            ("Phở chín", "Phở bò chín mềm", 55000),
            ("Phở bò viên", "Phở bò viên gân", 50000),
            ("Quẩy", "Quẩy giòn ăn kèm phở", 5000),
            ("Trà đá", "Trà đá miễn đường", 5000),
        ],
    },
    {
        "name": "Cơm Tấm Sài Gòn",
        "address": "45 Lê Văn Sỹ, Quận 3, TP.HCM",
        "phone": "028 3930 0202",
        "items": [
            ("Cơm tấm sườn bì chả", "Sườn nướng, bì, chả trứng", 60000),
            ("Cơm sườn nướng", "Sườn nướng mật ong", 50000),
            ("Cơm gà nướng", "Gà nướng sả", 55000),
            ("Canh khổ qua", "Khổ qua hầm thịt", 20000),
            ("Trà đào", "Trà đào cam sả", 25000),
        ],
    },
    {
        "name": "Bún Chả Phố",
        "address": "88 Nguyễn Thị Minh Khai, Quận 3, TP.HCM",
        "phone": "028 3829 0303",
        "items": [
            ("Bún chả", "Bún chả Hà Nội, thịt nướng than hoa", 55000),
            ("Bún chả đặc biệt", "Thêm nem và chả viên", 70000),
            ("Nem rán", "Nem rán giòn, phần 4 cuốn", 35000),
            ("Chè thái", "Chè thái trái cây", 25000),
            ("Nước chanh", "Chanh tươi vắt", 20000),
        ],
    },
]


def run_seed(db: Session) -> None:
    if db.execute(select(Restaurant.id).limit(1)).first() is not None:
        return
    for entry in SEED_DATA:
        restaurant = Restaurant(name=entry["name"], address=entry["address"], phone=entry["phone"])
        db.add(restaurant)
        db.flush()  # lấy id
        for name, description, price in entry["items"]:
            db.add(MenuItem(restaurant_id=restaurant.id, name=name, description=description, price=price))
    db.commit()
    logger.info("Đã tạo dữ liệu mẫu: %s nhà hàng", len(SEED_DATA))
