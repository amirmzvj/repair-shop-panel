class SecurityHeadersMiddleware:
    """CSP + hardening headers; panel is private, self-hosted assets only."""
    def __init__(self,get_response): self.get_response=get_response
    def __call__(self,request):
        r=self.get_response(request)
        r.setdefault("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
        r.setdefault("Permissions-Policy","camera=(), microphone=(), geolocation=()")
        r.setdefault("Cross-Origin-Opener-Policy","same-origin")
        return r
