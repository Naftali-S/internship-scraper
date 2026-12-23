from concurrent.futures import ThreadPoolExecutor
from companies import COMPANIES 
from workday import scrape_workday
from lever import scrape_lever
from ashby import scrape_ashby
from smartrecruiters import scrape_smartrecruiters
from workable import scrape_workable
from oracle import scrape_oracle
from eightfold import scrape_eightfold
from bamboohr import scrape_bamboohr
from dayforce import scrape_dayforce
from successfactors import scrape_successfactors
from jibe import scrape_jibe
from database import get_connection, init_db, get_existing_keys, save_postings, record_runs, recent_counts, last_status
from notifier import send_digest
import health

def scrape_company(company):
    """Route a company entry to the right platform scraper."""
    ats = company["ats"]
    # Which countries to search ("ca", "uk"); only scrapers that search by
    # location server-side need it, the rest filter locally.
    regions = company.get("regions", ["ca"])
    if ats == "workday":
        return scrape_workday(company["name"], company["tenant"], company["dc"], company["site"], regions)
    # future: elif ats == "greenhouse": return scrape_greenhouse(...)
    if ats == "lever":
        return scrape_lever(company["name"], company["slug"])
    if ats == "ashby":
        return scrape_ashby(company["name"], company["slug"])
    if ats == "smartrecruiters":
        return scrape_smartrecruiters(company["name"], company["slug"], regions)
    if ats == "workable":
        return scrape_workable(company["name"], company["account_id"])
    if ats == "oracle":
        return scrape_oracle(company["name"], company["pod"], company["site"], regions)
    if ats == "eightfold":
        return scrape_eightfold(company["name"], company["host"], company["domain"], regions)
    if ats == "bamboohr":
        return scrape_bamboohr(company["name"], company["subdomain"])
    if ats == "dayforce":
        return scrape_dayforce(company["name"], company["client"])
    if ats == "successfactors":
        return scrape_successfactors(company["name"], company["host"])
    if ats == "jibe":
        return scrape_jibe(company["name"], company["host"])
    raise ValueError(f"Unknown ATS '{ats}' for {company['name']}")

def _scrape_safe(company):
    name = company["name"]
    try:
        postings = scrape_company(company)
        return (name, postings, "ok", None)
    except Exception as e:
        print(f" ! {name} failed: {e}")
        return (name, [], "error", str(e))
    
def run():
    conn = get_connection()
    init_db(conn)

    # Workday rate-limits bursts from one address, so its companies go one at a
    # time while everything else runs in parallel alongside them.
    workday = [c for c in COMPANIES if c["ats"] == "workday"]
    others = [c for c in COMPANIES if c["ats"] != "workday"]
    with ThreadPoolExecutor(max_workers=1) as wd_pool, ThreadPoolExecutor(max_workers=6) as pool:
        wd_results = wd_pool.map(_scrape_safe, workday)
        other_results = pool.map(_scrape_safe, others)
        outcomes = list(wd_results) + list(other_results)

    postings = []
    for name, company_postings, status, error in outcomes:
        postings.extend(company_postings)

    # Read each company's baseline BEFORE recording this run, so the baseline
    # reflects prior runs only, then flag, then record this run.
    baselines = {name: recent_counts(conn, name, limit=health.WINDOW)
                 for name, _, _, _ in outcomes}
    previous = {name: last_status(conn, name) for name, _, _, _ in outcomes}
    flags = health.evaluate(outcomes, baselines)
    alert = health.should_alert(outcomes, baselines, previous)
    record_runs(conn, outcomes)

    # Keep postings never seen before, and only once each in case a scraper
    # returned the same job twice in this run.
    seen = get_existing_keys(conn)
    new = []
    for p in postings:
        if p.unique_key not in seen:
            seen.add(p.unique_key)
            new.append(p)

    send_digest(new, flags, alert)
    save_postings(conn, new)
    conn.close()

    print(f"Scanned {len(COMPANIES)} companies, kept {len(postings)} relevant, {len(new)} new")
    for f in flags:
        print(f"  HEALTH: {f}")
    for p in new[:20]:
        print(f"  NEW: {p.company} | {p.title} | {p.location}")

if __name__ == "__main__":
    run()