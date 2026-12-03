"""Identidad de red: confiar en Vercel solo en su adaptador de despliegue."""
from ipaddress import ip_address


def client_ip(request, *, vercel=False):
    if vercel:
        forwarded = request.headers.get("x-vercel-forwarded-for", "").strip()
        try:
            return str(ip_address(forwarded))
        except ValueError:
            pass
    return request.client.host if request.client else "unknown"
