from gates.auth.stripe_multi import _stripe_auth
LINK = "https://jordanstreasurechest.com/"

def mejorstripe3(ccx, proxy_str=None):
    return _stripe_auth(LINK, ccx, proxy_str)