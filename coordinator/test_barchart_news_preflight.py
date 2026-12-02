import unittest
from barchart_news_preflight import review_news_fixture
NOW="2026-12-02T09:50:30Z"
def fixture():
    return dict(sourceDataMode="SYNTHETIC_TEST_ONLY",newsCheckedUTC=NOW,calendarCheckedUTC=NOW,
        headlines=[dict(id="TEST.NEWS",category="GEOPOLITICAL",publishedUTC="2026-12-02T09:49:00Z",
        availableUTC="2026-12-02T09:49:05Z",receivedUTC="2026-12-02T09:49:10Z")],
        events=[dict(id="TEST.CPI",kind="CPI",currency="USD",scheduledUTC="2026-12-02T10:00:00Z",
        scheduleKnownUTC="2026-12-01T09:00:00Z",scheduleReceivedUTC="2026-12-01T09:01:00Z",
        forecast=2.5,forecastKnownUTC="2026-12-02T09:00:00Z",forecastReceivedUTC="2026-12-02T09:01:00Z",
        previous=2.4,actual=None,publishedUTC=None,receivedUTC=None,revisedActual=None,
        revisionPublishedUTC=None,revisionReceivedUTC=None)])
def released():
    f=fixture()
    f["events"][0].update(scheduledUTC="2026-12-02T09:30:00Z",actual=0,
        publishedUTC="2026-12-02T09:30:01Z",receivedUTC="2026-12-02T09:30:02Z")
    return f
class TestNews(unittest.TestCase):
    def check(self,f,reason=None):
        r=review_news_fixture(f,decision_utc=NOW)
        self.assertEqual(r["signal"],"WAIT")
        for k in ("executable","paperOrdersAllowed","liveDataValidated","licenseVerified",
                  "fullNewsCoverageVerified","completeCalendarVerified","directionalVote"):
            self.assertIs(r[k],False)
        self.assertEqual(r["sourceRequestsMade"],0)
        if reason:
            self.assertIn(reason,r["blockingReasons"])
            self.assertFalse(r["syntheticShapePassed"])
            self.assertIsNone(r["syntheticCounts"])
        else:self.assertTrue(r["syntheticShapePassed"])
        return r
    def test_scheduled(self):
        r=self.check(fixture());self.assertTrue(r["knownEventWindowVeto"])
        self.assertEqual(r["syntheticCounts"]["scheduled"],1)
    def test_zero_actual(self):
        self.assertEqual(self.check(released())["syntheticCounts"]["released"],1)
    def test_future_actual(self):
        f=fixture();f["events"][0].update(actual=0,publishedUTC=NOW,receivedUTC=NOW)
        self.check(f,"PRE_RELEASE_ACTUAL")
    def test_late_headline(self):
        f=fixture();f["headlines"][0]["receivedUTC"]="2026-12-02T09:50:31Z"
        self.check(f,"INVALID_OR_FUTURE_RECEIPT")
    def test_stale_feeds(self):
        for k in ("newsCheckedUTC","calendarCheckedUTC"):
            f=fixture();f[k]="2026-12-02T09:20:29Z"
            self.check(f,"STALE_OR_FUTURE_FEED_CHECK")
    def test_duplicate(self):
        f=fixture();f["headlines"].append(f["headlines"][0].copy())
        self.check(f,"DUPLICATE_RECORD")
    def test_forecast_after_release(self):
        f=released();f["events"][0].update(forecastKnownUTC="2026-12-02T09:31:00Z",forecastReceivedUTC="2026-12-02T09:31:01Z")
        self.check(f,"POST_RELEASE_FORECAST")
    def test_valid_revision(self):
        f=released();f["events"][0].update(revisedActual=1,revisionPublishedUTC="2026-12-02T09:40:00Z",revisionReceivedUTC="2026-12-02T09:40:01Z")
        self.assertEqual(self.check(f)["syntheticCounts"]["revisions"],1)
    def test_future_revision(self):
        f=released();f["events"][0].update(revisedActual=1,revisionPublishedUTC="2026-12-02T09:55:00Z",revisionReceivedUTC="2026-12-02T09:55:01Z")
        self.check(f,"INVALID_OR_FUTURE_RECEIPT")
    def test_revision_without_actual(self):
        f=fixture();f["events"][0]["revisedActual"]=0
        self.check(f,"RESULT_METADATA_WITHOUT_ACTUAL")
    def test_empty_not_coverage(self):
        f=fixture();f["headlines"]=[];f["events"]=[]
        self.assertFalse(self.check(f)["fullNewsCoverageVerified"])
    def test_real_mode_rejected(self):
        f=fixture();f["sourceDataMode"]="recorded"
        self.check(f,"OFFLINE_NEWS_FIXTURE_REQUIRED")
if __name__=="__main__":
    unittest.main()
