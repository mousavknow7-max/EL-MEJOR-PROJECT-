from gates.auth.stripe_multi import _stripe_auth
LINK = "https://puravitawellness.com/"

def mejorstripe6(ccx, proxy_str=None):
    return _stripe_auth(LINK, ccx, proxy_str)



