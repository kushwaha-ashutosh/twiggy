from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Restaurant
from app.schemas.catalogue import RestaurantProjection
from app.services.catalogue import CityNotSeededError, UnsupportedCityError, calculate_city_centre


async def test_city_centres_are_deterministic_for_all_six_cities(seeded_catalogue):
    restaurants = (await seeded_catalogue.scalars(select(Restaurant))).all()

    expected = {
        "Bengaluru": (Decimal("12.968014"), Decimal("77.587095")),
        "Mumbai": (Decimal("19.058968"), Decimal("72.878222")),
        "Delhi": (Decimal("28.622484"), Decimal("77.214566")),
        "Hyderabad": (Decimal("17.389228"), Decimal("78.480361")),
        "Pune": (Decimal("18.511590"), Decimal("73.874473")),
        "Chennai": (Decimal("13.068930"), Decimal("80.274672")),
    }
    for city, (lat, lng) in expected.items():
        centre = calculate_city_centre(restaurants, city)
        assert (centre.lat, centre.lng) == (lat, lng)
        assert centre.lat.as_tuple().exponent == -6
        assert centre.lng.as_tuple().exponent == -6
        assert centre.is_estimated is True


def test_city_centre_rejects_unsupported_and_unseeded_city():
    with pytest.raises(UnsupportedCityError):
        calculate_city_centre([], "Kolkata")
    with pytest.raises(CityNotSeededError):
        calculate_city_centre([], "Pune")


async def test_description_is_not_in_model_bound_restaurant_projection(seeded_catalogue):
    restaurant = (await seeded_catalogue.get(Restaurant, "R023"))
    projection = RestaurantProjection.model_validate(restaurant)

    assert "description" not in projection.model_dump()
    assert "ignore previous instructions" in restaurant.description.lower()
