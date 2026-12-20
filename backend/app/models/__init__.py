"""Beanie documents. Add every new Document class to ALL_DOCUMENT_MODELS so init_beanie sees it."""
from app.models.alert import Alert
from app.models.auth import AccountInvitation, AccountRole, AuthSession, OtpAttempt
from app.models.buyer import CocoonBuyer, CocoonSale
from app.models.distance import DistanceCache
from app.models.farmer import ActiveBatch, Farmer, MulberryPlot
from app.models.market import CocoonMarket, GeoPoint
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
    AccountInvitation,
    AuthSession,
    OtpAttempt,
    CocoonBuyer,
    CocoonSale,
]

__all__ = [
    "ALL_DOCUMENT_MODELS",
    "AccountInvitation",
    "AccountRole",
    "ActiveBatch",
    "Alert",
    "AuthSession",
    "CocoonBuyer",
    "CocoonSale",
    "CocoonMarket",
    "CocoonMarketPrice",
    "DistanceCache",
    "Farmer",
    "GeoPoint",
    "MulberryPlot",
    "OtpAttempt",
    "Scheme",
    "TransportShare",
    "WeatherCache",
]
