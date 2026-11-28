from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIRequestFactory

from core.views import health


class HealthEndpointTests(SimpleTestCase):
    databases = set()
    def test_health_endpoint_returns_service_name(self):
        factory = APIRequestFactory()
        request = factory.get("/api/health/")
        response = health(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["service"], "tinyPay")
        self.assertIn(response.data["status"], ("ok", "degraded"))
        self.assertIn("database", response.data)
        self.assertIn("amounts_kobo", response.data)

    @override_settings(TINYPAY_AMOUNTS_KOBO=[2000, 3000, 5000, 9000, 10000])
    def test_health_exposes_configured_amounts(self):
        factory = APIRequestFactory()
        request = factory.get("/api/health/")
        response = health(request)

        self.assertEqual(
            response.data["amounts_kobo"],
            [2000, 3000, 5000, 9000, 10000],
        )

    def test_health_url_is_registered(self):
        self.assertEqual(reverse("health"), "/api/health/")
