"""Beanie documents. Add every new Document class to ALL_DOCUMENT_MODELS so init_beanie sees it."""
from app.models.alert import Alert
from app.models.auth import AccountRole, AuthSession, UsernameCredential
from app.models.buyer import CocoonBuyer, CocoonSale, WormOrder, WormOrderStatus, WormSupplier
from app.models.chat import ChatMessage, ChatThread
from app.models.distance import DistanceCache
from app.models.farmer import ActiveBatch, Farmer, MulberryPlot
from app.models.market import CocoonMarket, GeoPoint
from app.models.officer import SericultureOfficer
from app.models.price import CocoonMarketPrice
from app.models.scheme import Scheme
from app.models.transport import TransportShare
from app.models.weather import WeatherCache

ALL_DOCUMENT_MODELS = [
    Farmer,
    CocoonMarket,
    CocoonMarketPrice,
    WeatherCache,
    Alert,
    DistanceCache,
    TransportShare,
    Scheme,
    AuthSession,
    CocoonBuyer,
    CocoonSale,
    UsernameCredential,
    WormSupplier,
    WormOrder,
    SericultureOfficer,
    ChatThread,
    ChatMessage,
]

__all__ = [
    "ALL_DOCUMENT_MODELS",
    "AccountRole",
    "ActiveBatch",
    "Alert",
    "AuthSession",
    "CocoonBuyer",
    "CocoonSale",
    "ChatMessage",
    "ChatThread",
    "CocoonMarket",
    "CocoonMarketPrice",
    "DistanceCache",
    "Farmer",
    "GeoPoint",
    "MulberryPlot",
    "Scheme",
    "SericultureOfficer",
    "TransportShare",
    "UsernameCredential",
    "WeatherCache",
    "WormOrder",
    "WormOrderStatus",
    "WormSupplier",
]
