from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class RegisterTests(TestCase):
    def test_register_creates_custom_user_and_logs_in(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newshopper",
                "password1": "shopper-pass-123",
                "password2": "shopper-pass-123",
            },
        )
        self.assertRedirects(response, reverse("product_list"))
        user = User.objects.get(username="newshopper")
        self.assertFalse(user.is_vendor)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
