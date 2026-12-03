"""Bounded Helious trial REST diagnostic. No trading or market admission."""
import json
import os
import urllib.request
import urllib.error

BASE = "https://api.helious.io"
PATHS = ("/v1/me", "/v1/rates", "/v1/calendar", "/v1/feed?limit=5")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def probe(*, authorized=False, key=None, opener=None):
    out = {"signal":"WAIT","executable":False,"paperOrdersAllowed":False,
           "liveOrdersAllowed":False,"marketDataValidated":False,
           "requestAttempts":0,"responses":[],"status":"BLOCKED"}
    if authorized is not True or not isinstance(key,str) or not key.startswith("hel_") or len(key)>512 or any(c.isspace() for c in key):
        return out
    op = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    for path in PATHS:
        row={"endpoint":path.split("?")[0],"status":"BLOCKED"}
        out["responses"].append(row)
        out["requestAttempts"]+=1
        try:
            req=urllib.request.Request(BASE+path,headers={"Authorization":"Bearer "+key,"Accept":"application/json"})
            with op.open(req,timeout=12) as response:
                raw=response.read(524289)
                if response.status!=200 or len(raw)>524288:
                    return out
            obj=json.loads(raw)
            if not isinstance(obj,(dict,list)) or not obj:
                return out
            row["status"]="HTTP_200_JSON"
            # No provider values, strings, account identifiers, timestamps or keys in logs.
            if path=="/v1/me" and isinstance(obj,dict):
                plan=obj.get("plan")
                if isinstance(plan,str) and plan.lower() in ("free","starter","pro","ultimate","sample","squawk"):
                    row["recognizedPlan"]=plan.lower()
                # Explicit free or delayed tier is not a reason to spend further credits.
                if row.get("recognizedPlan") in ("free","starter","sample","squawk"):
                    return out
            if isinstance(obj,dict) and (obj.get("error") or obj.get("errors")):
                row["status"]="APPLICATION_ERROR"
                return out
        except urllib.error.HTTPError as exc:
            row["status"]="HTTP_REJECTED"
            row["httpStatus"]=exc.code if exc.code in (400,401,403,404,429,500,502,503,504) else "OTHER"
            return out
        except Exception:
            row["status"]="TRANSPORT_OR_JSON_REJECTED"
            return out
    out["status"]="REST_RESPONSES_OBSERVED_ONLY"
    return out

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--bounded-trial",action="store_true")
    args=p.parse_args()
    r=probe(authorized=args.bounded_trial,key=os.environ.pop("HELIOUS_API_KEY",None))
    print(json.dumps(r,sort_keys=True))
    raise SystemExit(0 if r["status"]=="REST_RESPONSES_OBSERVED_ONLY" else 1)
