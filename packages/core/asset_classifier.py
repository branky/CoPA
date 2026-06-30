from pathlib import Path

import yaml

from core.schemas import AssetClass


def load_asset_class_map(config_dir: str = "config") -> dict[str, AssetClass]:
    path = Path(config_dir) / "asset_class_map.yaml"
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text()) or {}
    result: dict[str, AssetClass] = {}
    for symbol, cls in (data.get("symbols") or {}).items():
        result[symbol.upper()] = AssetClass(cls)
    return result


def load_target_allocation(config_dir: str = "config") -> dict[str, float]:
    path = Path(config_dir) / "target_allocation.yaml"
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text()) or {}
    return {k: float(v) for k, v in (data.get("allocations") or {}).items()}


def classify_symbol(symbol: str, config_dir: str = "config") -> AssetClass:
    symbol = symbol.upper()
    mapping = load_asset_class_map(config_dir)
    if symbol in mapping:
        return mapping[symbol]
    if symbol in ("CASH", "USD", "SPAXX", "VMFXX"):
        return AssetClass.CASH
    path = Path(config_dir) / "asset_class_map.yaml"
    defaults = {}
    if path.exists():
        data = yaml.safe_load(path.read_text()) or {}
        defaults = data.get("defaults") or {}
    default_key = "unknown"
    if symbol.endswith("B") or "BND" in symbol:
        default_key = "bond"
    return AssetClass(defaults.get(default_key, "us_equity"))
