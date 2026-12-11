from gates.auth.stripe_multi import _stripe_auth
LINK = "https://ecogirlshop.com/"

def mejorstripe5(ccx, proxy_str=None):
    return _stripe_auth(LINK, ccx, proxy_str)



