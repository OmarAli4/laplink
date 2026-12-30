from django.apps import AppConfig


class ShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shop'

    def ready(self):
        import shop.logins  # noqa: F401
        import shop.signals  # noqa: F401
        import shop.search.signals  # noqa: F401
