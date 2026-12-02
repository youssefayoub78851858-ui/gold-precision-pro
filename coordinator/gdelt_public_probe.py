"""One bounded public GDELT DOC probe; only aggregate diagnostics.

Not a news admission gate. GDELT seen time is not original release time.
No account, credentials, article downloads, persistent data or trade calls.
"""
import datetime as dt
import json
import urllib.error
import urllib.request
import urllib.parse

URL="https://api.gdeltproject.org/api/v2/doc/doc?"+urllib.parse.urlencode({
    "query":'gold "federal reserve"', "mode":"artlist","format":"json",
    "maxrecords":5,"timespan":"24h"})
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def main():
    result=dict(source="GDELT",signal="WAIT",executable=False,
                paperOrdersAllowed=False,fullNewsCoverageVerified=False,
                publicationClockVerified=False,requestAttempts=1,articleCount=0,
                observedWithin30Minutes=0,rawArticlesStored=False,
                status="UNAVAILABLE")
    try:
        opener=urllib.request.build_opener(NoRedirect())
        req=urllib.request.Request(URL,headers={"Accept":"application/json",
             "User-Agent":"PrivateResearchReadOnlyProbe/1.0"})
        with opener.open(req,timeout=25) as response:
            raw=response.read(262145)
            if response.status!=200 or len(raw)>262144:
                raise ValueError("invalid response")
        payload=json.loads(raw)
        articles=payload.get("articles") if isinstance(payload,dict) else None
        if not isinstance(articles,list) or len(articles)>5:
            raise ValueError("invalid article list")
        now=dt.datetime.now(dt.timezone.utc)
        fresh=0
        for a in articles:
            if not isinstance(a,dict) or not isinstance(a.get("title"),str) or not isinstance(a.get("url"),str):
                raise ValueError("invalid row")
            stamp=dt.datetime.strptime(a["seendate"],"%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
            if 0<=(now-stamp).total_seconds()<=1800:
                fresh+=1
        result.update(status="PUBLIC_RESPONSE_OBSERVED_NOT_NEWS_ADMISSION",
                      articleCount=len(articles),observedWithin30Minutes=fresh)
    except urllib.error.HTTPError as exc:
        result.update(status="HTTP_ERROR",httpStatus=exc.code)
    except (OSError,ValueError,KeyError,TypeError):
        result["status"]="NETWORK_OR_SCHEMA_UNVERIFIED"
    print(json.dumps(result,sort_keys=True))
    return 0 if result["status"]=="PUBLIC_RESPONSE_OBSERVED_NOT_NEWS_ADMISSION" else 1
if __name__=="__main__":
    raise SystemExit(main())
