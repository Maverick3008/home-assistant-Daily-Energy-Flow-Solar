"""Check the bundled square brand asset before publication."""
from pathlib import Path

from PIL import Image


def test_brand_icon():
    """Both themes and the logo view should use the same square artwork."""
    brand = Path(__file__).resolve().parents[1] / "custom_components/daily_energy_flow_solar/brand"
    assert sorted(path.name for path in brand.glob("*.png")) == ["icon.png"]
    with Image.open(brand / "icon.png") as icon:
        assert icon.format == "PNG"
        assert icon.size == (256, 256)
        icon.verify()
