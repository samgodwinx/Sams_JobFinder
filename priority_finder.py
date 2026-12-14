"""Local launch: python3 priority_finder.py"""
import csv, re, json, html, webbrowser, threading
from pathlib import Path
from urllib.request import urlopen
from socketserver import ThreadingMixIn
from wsgiref.simple_server import make_server, WSGIServer
from time import monotonic
ROOT = Path(__file__).resolve().parent
# Candidate legal names. Check names against the local register.
BOARDS = {
    "monzo": ["Monzo Bank Limited"],
    "deliveroo": ["Roofoods Limited"],
    "stripe": ["Stripe Payments UK Limited"],
    "cloudflare": ["Cloudflare Limited"],
    "datadog": ["Datadog UK Limited"],
    "anthropic": ["Anthropic UK Limited"],
    "deepmind": ["DeepMind Technologies Limited"],
    "elastic": ["Elastic Software UK Limited"],
    "grafanalabs": ["Grafana Labs UK Limited"],
    "reddit": ["Reddit UK Limited"],
    "spotify": ["Spotify Limited"],
    "discord": ["Discord UK Limited"]
}
# Additional candidate boards, checked against the local register.
for line in """wise|Wise Payments Limited|TransferWise Limited
starlingbank|Starling Bank Limited
gocardless|GoCardless Limited
checkoutcom|Checkout Ltd|Checkout.com UK Limited
marshmallow|Marshmallow Technology Limited
clearscore|Clear Score Technology Limited
zopa|Zopa Bank Limited
improbable|Improbable Worlds Limited
graphcore|Graphcore Limited
wayve|Wayve Technologies Limited
palantir|Palantir Technologies UK Ltd
arm|Arm Limited
canonical|Canonical UK Limited|Canonical Group Limited
gitlab|GitLab UK Limited
mongodb|MongoDB UK Limited
twilio|Twilio UK Limited
airbnb|Airbnb UK Limited
pinterest|Pinterest UK Limited
figma|Figma UK Limited
doordash|DoorDash UK Limited
duolingo|Duolingo UK Limited
elastic|Elasticsearch Limited
hubspot|HubSpot UK Limited
snyk|Snyk Limited
samsara|Samsara Networks Limited
databricks|Databricks UK Limited
robinhood|Robinhood U.K. Ltd
coinbase|CB Payments Ltd|Coinbase UK Ltd
block|Squareup Europe Ltd
adyen|Adyen UK Limited
bloomandwild|Bloom and Wild Limited
multiverse|Multiverse Group Limited
octoenergy|Octopus Energy Limited
man-group|Man Group plc
janestreet|Jane Street Europe Limited
hudsonrivertrading|Hudson River Trading Europe Ltd
optiver|Optiver London Limited
imc|IMC Trading UK Limited
thetradedesk|The Trade Desk UK Limited
snap|Snap Group Limited
a:OpenAI|OpenAI UK Limited
a:linear|Linear Orbit UK Limited
a:elevenlabs|Eleven Labs Ltd
a:posthog|PostHog UK Limited
a:lovable|Lovable UK Limited
a:deel|Deel UK Ltd
a:replit|Replit UK Limited
a:quantexa|Quantexa Limited
a:Notion|Notion Labs UK Limited
a:ramp|Ramp Business UK Limited
a:synthesia|Synthesia Limited
a:ashby|Ashby UK Limited
l:spotify|Spotify Limited
l:palantir|Palantir Technologies UK Ltd
l:octoenergy|Octopus Energy Limited
l:zoopla|Zoopla Limited
l:tractable|Tractable Ltd
l:GoCardless|GoCardless Limited
l:mistral|Mistral AI UK Limited""".splitlines():
    key,*names=line.split('|')
    BOARDS.setdefault(key,[]).extend(names)

def norm(s):
    return re.sub(r'[^a-z0-9]', '', re.sub(r'\bltd\.?$', 'limited', s.strip().lower()))

def register():
    with (ROOT/'worker_register.csv').open(encoding='utf-8-sig',newline='') as f:
        return {norm(r['Organisation Name']):r['Organisation Name']
                for r in csv.DictReader(f) if (r['Route'] or '').strip()=='Skilled Worker'
                and r['Organisation Name']}

def fetch(board):
    try:
        if board.startswith(('a:', 'l:')):
            kind,key=board.split(':')
            url=('https://api.ashbyhq.com/posting-api/job-board/'+key if kind=='a'
                 else 'https://api.lever.co/v0/postings/'+key+'?mode=json')
            with urlopen(url,timeout=12) as f:
                payload=json.load(f)
            if kind=='a':
                return [dict(id=x['id'], title=x['title'], content=x.get('descriptionPlain'),
                    absolute_url=x['jobUrl'],location=dict(name=x.get('location')))
                    for x in payload['jobs'] if x.get('isListed', True)]
            return [dict(id=x['id'],title=x['text'],absolute_url=x['hostedUrl'],
                    location=dict(name=x['categories'].get('location')),
                    content=' '.join([x.get('descriptionPlain') or '']+
                    [v.get('content') or '' for v in x.get('lists',[])]+[x.get('additionalPlain') or '']))
                    for x in payload]
        url = f'https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true'
        with urlopen(url,timeout=12) as f:
            jobs=json.load(f)['jobs']
            return jobs if isinstance(jobs,list) else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None

FIELDS = {
"Medical & healthcare":"nurse doctor physician clinician clinical surgeon pharmacist dental dentist radiographer paramedic midwife therapist psychologist healthcare medical physiotherapist gp",
"Care & social services":"care carer social_worker safeguarding support_worker childcare",
"Education & training":"teacher teaching lecturer tutor trainer education professor instructor",
"Hospitality & food":"chef waiter waitress cook barista hotel hospitality bartender restaurant kitchen catering housekeeping",
"Transport & logistics":"driver delivery courier warehouse logistics supply_chain transport freight fleet pilot",
"Construction & trades":"construction plumber electrician carpenter builder welder surveyor bricklayer roofer",
"Retail":"retail cashier store shop merchandiser",
"Manufacturing & maintenance":"manufacturing assembly machinist factory maintenance production operative mechanic",
"Science & research":"scientist laboratory lab chemistry biology research researcher biomedical biotech",
"Technology & data":"software data cloud developer devops cybersecurity frontend backend full_stack ai machine_learning it technical programmer platform infrastructure network systems sre",
"Engineering":"engineer engineering technician architect mechanical electrical civil",
"Finance & accounting":"finance financial accounting accountant audit tax payroll banking investment treasury actuary",
"Legal & compliance":"lawyer solicitor counsel legal compliance fraud risk regulatory",
"HR & recruitment":"hr recruiter recruiting recruitment talent people human_resources",
"Sales & partnerships":"sales account_executive account_manager business_development partnerships",
"Marketing & communications":"marketing communications content brand copywriter seo media pr",
"Customer service":"customer client support helpdesk receptionist",
"Design & creative":"design designer ux ui artist creative video writer graphic",
"Environment & agriculture":"farm farmer agriculture environmental sustainability energy ecologist gardener",
"Public services & security":"police firefighter security council government civil_service",
"Cleaning & facilities":"cleaner cleaning facilities caretaker janitor",
"Business & administration":"business admin administrator assistant secretary consultant strategy executive director",
"Product & operations":"product project programme program operations procurement manager analyst"
}
def category(title):
    words=' '+re.sub('[^a-z0-9]+',' ',title.lower())+' '
    for field, keys in FIELDS.items():
        if any(' '+k.replace('_',' ')+' ' in words for k in keys.split()):
            return field
    return 'Other / unclassified'

def classify(body):
    s=' '.join(re.sub('<[^>]*>', ' ', html.unescape(body)).split())
    for label,pattern in [
        ('Red',r"\b(?:no|without|unable|cannot|can't|do not|will not|not able|ineligible)\b[^.!?]{0,45}\bsponsor\w*|sponsorship (?:is )?(?:not|unavailable)"),
        ('Green',r"visa sponsorship (?:is )?(?:available|provided|offered)|we (?:can|will|offer|provide) (?:visa sponsorship|sponsor visas)")]:
        m=re.search(pattern,s,re.I)
        if m:
            left=max(s.rfind(c,0,m.start()) for c in '.!?')
            end=re.search(r'[.!?](?=\s|$)',s[m.end():])
            right=m.end()+end.end() if end else len(s)
            start=left+1
            if m.start()-start>100:
                start=m.start()
            excerpt=s[start:right].strip()
            if start==m.start() and left+1<start and s[left+1:start].strip():
                excerpt='… '+excerpt
            if len(excerpt)>400:
                excerpt=excerpt[:400].rsplit(' ',1)[0]+'…'
            elif not end:
                excerpt=excerpt.rstrip(' ,;:')+'…'
            return label, excerpt
    return 'Yellow','No clear sponsorship wording found.'


try:
    names = register()
except (OSError, ValueError, KeyError, csv.Error, AttributeError):
    names = {}

def jobs_for(board):
    """Turn one employer feed into the fields the browser needs."""
    batch = fetch(board)
    if batch is None:
        return None
    company = next((names[norm(n)] for n in BOARDS[board] if norm(n) in names), None)
    rows = []
    for j in batch:
        if not isinstance(j,dict): continue
        loc=j.get('location')
        loc=str((loc.get('name') if isinstance(loc,dict) else loc) or '')
        if not re.search(r'\b(UK|U\.K|United Kingdom|Great Britain|London|England|Scotland|Manchester|Wales|Northern Ireland|Belfast|Edinburgh|Cardiff|Bristol|Leeds|Glasgow|Birmingham|Oxford|Cambridge|Liverpool|Newcastle|Reading|Brighton|Nottingham|Sheffield|Leicester|York|Coventry|Southampton|Bath|Aberdeen|Swansea)\b',loc,re.I): continue
        if re.search(r'Ontario|Canada|New London|Kentucky|New York$|Massachusetts|, MA\b|Alabama',loc,re.I): continue
        link=str(j.get('absolute_url') or '')
        if not link.startswith('https://'): continue
        title=str(j.get('title') or 'Untitled vacancy')
        label,proof=classify(str(j.get('content') or ''))
        rows.append(dict(name=company or BOARDS[board][0], title=title, loc=loc,
                         field=category(title), link=link, label=label, proof=proof,
                         note="Register name match" if company else "Register match unconfirmed"))
    return rows

cache = {}
locks = {board: threading.Lock() for board in BOARDS}

def feeds(environ, start_response):
    """Serve the page, browser code and one JSON endpoint per employer."""
    path = environ["PATH_INFO"]
    status = "200 OK"
    kind = "application/json"
    if path == "/":
        body = (ROOT / "index.html").read_bytes()
        kind = "text/html"
    elif path == "/client.js":
        code = "const boards=" + json.dumps(list(BOARDS)) + ";\n"
        body = (code + (ROOT / "client.js").read_text(encoding="utf8")).encode()
        kind = "text/javascript"
    elif path.startswith("/jobs/") and path[6:] in BOARDS:
        board = path[6:]
        with locks[board]:
            expires, rows = cache.get(board, (0, None))
            if monotonic() >= expires:
                rows = jobs_for(board)
                cache[board] = (monotonic() + (30 if rows is None else 300), rows)
        if rows is None:
            status = "502 Bad Gateway"
        body = json.dumps(rows).encode()
    else:
        status = "404 Not Found"
        body = b'{}'
    start_response(status, [("Content-Type", kind+"; charset=utf-8"),
                            ("Content-Length",str(len(body)))])
    return [body]

from app import app
from flask import Response, request

@app.get('/client.js')
@app.get('/jobs/<board>')
def serve_feed(board=None):
    return Response.from_app(feeds, request.environ)

class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True

if __name__ == "__main__":
    with make_server("127.0.0.1", 8788, app, server_class=LocalServer) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        threading.Timer(0.4, webbrowser.open, args=[url]).start()
        server.serve_forever()
