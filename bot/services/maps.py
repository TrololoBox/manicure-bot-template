from typing import Optional
from urllib.parse import quote

def yandex_url(address: Optional[str] = None,
               lat: Optional[float] = None,
               lon: Optional[float] = None,
               zoom: int = 16) -> str:
    if lat is not None and lon is not None:
        return f"https://yandex.ru/maps/?ll={lon},{lat}&z={zoom}&pt={lon},{lat},pm2rdl"
    if address:
        return f"https://yandex.ru/maps/?text={quote(address)}"
    return "https://yandex.ru/maps/"
