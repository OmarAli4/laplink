def permissions_policy(get_response):
    """The store never needs these browser features, so third-party code can't ask for them."""
    def middleware(request):
        response = get_response(request)
        response.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()')
        return response
    return middleware
