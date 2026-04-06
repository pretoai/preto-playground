"""Management command to load the HiringCube - ResumeAI persona.

HiringCube.ai processes 50K resumes/day via batch, with 2K real-time API calls/day.
4 extraction layers on Gemini Flash + QPK scoring on Gemini Pro.

Designed to trigger:
  Rule 20 (Flash → Flash-Lite downgrade): 3 Flash features do simple extraction
  Rule 22 (Thinking token waste): QPK scoring on Pro outputs short JSON but burns thinking tokens
  Rule 23 (Context caching signal): Identical system prompt across all prompts per feature
  Rule 2  (Duplicate caching): 15% duplicate rate — same resume submitted to multiple roles

Usage:
    python manage.py load_hiringcube_persona [--reset]
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from personas.models import Feature, Persona, PromptTemplate, Variable


# ---------------------------------------------------------------------------
# Resume text pool — shared across the 3 Flash parsing features
# ---------------------------------------------------------------------------

RESUME_TEXTS = [
    (
        "Priya Sharma\nEmail: priya.sharma@mailbox.in | Phone: +91-9812345670\n"
        "Address: B-42 Green Park, New Delhi, Delhi 110016\n\n"
        "SUMMARY\nSoftware engineer with 6 years building Python microservices and React dashboards. "
        "Led migration of monolith to Kubernetes at Finova Tech. Open-source contributor.\n\n"
        "SKILLS\nPython, FastAPI, React, PostgreSQL, Redis, Kubernetes, Docker, AWS, CI/CD\n\n"
        "EXPERIENCE\nFinova Tech, Bengaluru — Senior Software Engineer (2021–Present)\n"
        "- Reduced API latency by 40% by introducing async processing and Redis caching\n"
        "- Led a 4-person team delivering payment reconciliation module\n\n"
        "EDUCATION\nB.Tech Computer Science, NIT Trichy, 2018\n\n"
        "CERTIFICATIONS\nAWS Solutions Architect Associate (2023)"
    ),
    (
        "Arjun Kapoor\nEmail: arjun.kapoor@promail.com | Phone: +91-9900887766\n"
        "Address: 14/3 Koramangala, Bengaluru, Karnataka 560034\n\n"
        "SUMMARY\nMarketing manager with 8 years in B2B SaaS. Scaled inbound pipeline from "
        "zero to 500 MQLs/month at TechStack Solutions. Strong in content and demand gen.\n\n"
        "SKILLS\nHubSpot, Salesforce, Google Analytics, SEMrush, LinkedIn Ads, Content Strategy\n\n"
        "EXPERIENCE\nTechStack Solutions, Bengaluru — Head of Marketing (2019–Present)\n"
        "- Grew organic traffic 3x in 18 months through SEO and thought leadership\n"
        "- Managed $2M annual marketing budget across paid, content, and events\n\n"
        "EDUCATION\nMBA Marketing, IIM Ahmedabad, 2016"
    ),
    (
        "Sneha Reddy\nEmail: sneha.reddy@datamail.io | Phone: +91-9871234560\n"
        "Address: Flat 501, Kondapur, Hyderabad, Telangana 500084\n\n"
        "SUMMARY\nData analyst with 4 years in e-commerce analytics. Expert in SQL and Python-based "
        "pipeline automation. Reduced reporting cycle from 3 days to 4 hours at ShopNow.\n\n"
        "SKILLS\nSQL, Python (pandas, numpy), Tableau, dbt, BigQuery, Airflow, Excel\n\n"
        "EXPERIENCE\nShopNow India, Hyderabad — Senior Data Analyst (2022–Present)\n"
        "- Built customer segmentation model that improved email CTR by 22%\n"
        "- Automated 15 weekly reports saving 20 analyst-hours per week\n\n"
        "EDUCATION\nB.Sc Statistics, Osmania University, 2020"
    ),
    (
        "Rahul Verma\nEmail: rahul.verma@salesmail.com | Phone: +91-9820001122\n"
        "Address: 7 Andheri East, Mumbai, Maharashtra 400069\n\n"
        "SUMMARY\nEnterprise sales representative with 7 years closing SaaS deals in BFSI vertical. "
        "Consistent top 5% performer. Managed accounts worth Rs 8 Cr ARR.\n\n"
        "SKILLS\nSalesforce CRM, Cold Outreach, Negotiation, Account Management, SaaS Sales\n\n"
        "EXPERIENCE\nCloudServe Inc., Mumbai — Account Executive (2020–Present)\n"
        "- Closed 3 enterprise deals worth Rs 2.5 Cr combined in Q3 FY24\n"
        "- Maintained 120% quota attainment for 4 consecutive quarters\n\n"
        "EDUCATION\nBBA, University of Mumbai, 2017"
    ),
    (
        "Kavita Nair\nEmail: kavita.nair@pmbox.in | Phone: +91-9944332211\n"
        "Address: 22 Baner Road, Pune, Maharashtra 411045\n\n"
        "SUMMARY\nProduct manager with 6 years in fintech. Launched mobile payment feature used by "
        "2M+ users. Strong in user research, PRDs, and cross-functional alignment.\n\n"
        "SKILLS\nJira, Figma, SQL, Mixpanel, A/B testing, Agile, Stakeholder Management\n\n"
        "EXPERIENCE\nPayEdge, Pune — Senior Product Manager (2021–Present)\n"
        "- Defined and shipped UPI AutoPay feature; reduced churn by 18%\n"
        "- Ran 40+ A/B tests improving onboarding conversion by 30%\n\n"
        "EDUCATION\nB.E. Electronics, COEP Pune, 2018"
    ),
    (
        "Vikram Singh\nEmail: vikram.singh@devmail.io | Phone: +91-9811223344\n"
        "Address: H-15, Sector 62, Noida, Uttar Pradesh 201309\n\n"
        "SUMMARY\nDevOps engineer with 5 years building CI/CD pipelines and managing cloud infra "
        "for 99.99% uptime SLA. Reduced deployment frequency from weekly to 50+ per day.\n\n"
        "SKILLS\nKubernetes, Terraform, Jenkins, GitLab CI, Prometheus, Grafana, AWS, GCP\n\n"
        "EXPERIENCE\nInfraWave, Noida — DevOps Lead (2022–Present)\n"
        "- Cut infrastructure costs 35% by rightsizing and auto-scaling policies\n"
        "- Led company-wide migration from EC2 to EKS in 3 months\n\n"
        "EDUCATION\nB.Tech IT, AKTU Lucknow, 2019"
    ),
    (
        "Meena Pillai\nEmail: meena.pillai@hrmail.in | Phone: +91-9866554433\n"
        "Address: 9th Cross, Jayanagar, Bengaluru, Karnataka 560041\n\n"
        "SUMMARY\nHR business partner with 9 years driving talent and culture programs. "
        "Built L&D framework from scratch at GlobalServe. SHRM-CP certified.\n\n"
        "SKILLS\nDarwinbox HRMS, Workday, Talent Acquisition, HRBP, L&D, Performance Mgmt, SHRM-CP\n\n"
        "EXPERIENCE\nGlobalServe BPO, Bengaluru — Senior HRBP (2019–Present)\n"
        "- Reduced attrition from 28% to 17% through stay-interview program\n"
        "- Designed 90-day onboarding plan adopted across 5 business units\n\n"
        "EDUCATION\nMBA HR, Symbiosis Pune, 2015"
    ),
    (
        "Anand Joshi\nEmail: anand.joshi@finmail.com | Phone: +91-9977665544\n"
        "Address: 3rd Floor, Nariman Point, Mumbai, Maharashtra 400021\n\n"
        "SUMMARY\nFinance analyst with 5 years in FP&A and financial modeling for manufacturing. "
        "Built 3-statement models for Rs 500 Cr revenue businesses. CFA Level II.\n\n"
        "SKILLS\nExcel (advanced), SAP, Power BI, Python for Finance, DCF modeling, CFA Level II\n\n"
        "EXPERIENCE\nMetalCorp India, Mumbai — Finance Analyst (2021–Present)\n"
        "- Saved Rs 1.2 Cr annually by identifying procurement cost anomalies via variance analysis\n"
        "- Automated monthly close process reducing cycle time from 8 to 3 days\n\n"
        "EDUCATION\nB.Com (Hons), St. Xavier's College Mumbai, 2019"
    ),
    (
        "Divya Menon\nEmail: divya.menon@mobiledev.io | Phone: +91-9833221100\n"
        "Address: 21 T Nagar, Chennai, Tamil Nadu 600017\n\n"
        "SUMMARY\nMobile developer with 4 years in React Native and Flutter. Shipped 6 production "
        "apps with combined 500K+ downloads. Expert in offline-first architecture.\n\n"
        "SKILLS\nReact Native, Flutter, Dart, TypeScript, Firebase, SQLite, CI/CD, App Store Connect\n\n"
        "EXPERIENCE\nMobiApps Studio, Chennai — Mobile Developer (2022–Present)\n"
        "- Built grocery delivery app (React Native) from scratch; 200K downloads in 6 months\n"
        "- Reduced app crash rate from 1.8% to 0.2% through systematic error tracking\n\n"
        "EDUCATION\nB.E. CSE, Anna University, 2020"
    ),
    (
        "Suresh Babu\nEmail: suresh.babu@bdmail.com | Phone: +91-9900112233\n"
        "Address: 45 Jubilee Hills, Hyderabad, Telangana 500033\n\n"
        "SUMMARY\nBusiness development manager with 10 years in enterprise IT services. "
        "Built partnerships with 3 Fortune 500 accounts. Expert in RFP response and solution selling.\n\n"
        "SKILLS\nBD Strategy, RFP Writing, Salesforce, Partner Management, Solution Selling\n\n"
        "EXPERIENCE\nTechBridge IT, Hyderabad — BD Manager (2018–Present)\n"
        "- Sourced Rs 15 Cr new business pipeline in FY24 through direct outreach and events\n"
        "- Signed 2 strategic partnerships with AWS and Microsoft\n\n"
        "EDUCATION\nMBA International Business, ICFAI Hyderabad, 2014"
    ),
    (
        "Rohit Gupta\nEmail: rohit.gupta@qamail.in | Phone: +91-9845678901\n"
        "Address: C-108 Sector 18, Gurgaon, Haryana 122001\n\n"
        "SUMMARY\nQA lead with 6 years automating test suites for SaaS platforms. "
        "Reduced regression cycle from 3 days to 4 hours at PayDirect. ISTQB Advanced certified.\n\n"
        "SKILLS\nSelenium, Cypress, Playwright, Python, JIRA, TestRail, API testing, ISTQB-AL\n\n"
        "EXPERIENCE\nPayDirect, Gurgaon — QA Lead (2021–Present)\n"
        "- Built automation suite covering 85% of regression; cut manual QA effort by 60%\n"
        "- Introduced chaos testing that caught 3 critical production issues pre-launch\n\n"
        "EDUCATION\nB.Tech CSE, MDU Rohtak, 2018"
    ),
    (
        "Pooja Iyer\nEmail: pooja.iyer@designmail.io | Phone: +91-9822334455\n"
        "Address: 7A Linking Road, Bandra West, Mumbai, Maharashtra 400050\n\n"
        "SUMMARY\nUI/UX designer with 5 years crafting mobile and web experiences for fintech and "
        "ed-tech. Strong in user research and Figma prototyping. Increased conversions 25% at EduLearn.\n\n"
        "SKILLS\nFigma, Adobe XD, User Research, Usability Testing, Design Systems, HTML/CSS basics\n\n"
        "EXPERIENCE\nEduLearn, Mumbai — Senior UX Designer (2022–Present)\n"
        "- Redesigned onboarding flow reducing drop-off from 65% to 40%\n"
        "- Built and maintained design system used by 12-person product team\n\n"
        "EDUCATION\nBDes Visual Communication, NID Ahmedabad, 2019"
    ),
]

# ---------------------------------------------------------------------------
# Parsed resume JSON pool — feeds into QPK scoring (Feature 4)
# ---------------------------------------------------------------------------

PARSED_RESUME_JSONS = [
    '{"full_name":"Priya Sharma","email":"priya.sharma@mailbox.in","phone":"+91-9812345670","city":"New Delhi","skills":["Python","FastAPI","React","PostgreSQL","Redis","Kubernetes","Docker","AWS"],"experience":[{"company":"Finova Tech","title":"Senior Software Engineer","start":"2021-07","end":"present","duration_months":33}],"education":[{"degree":"B.Tech Computer Science","institution":"NIT Trichy","year":2018}],"total_experience_years":6}',
    '{"full_name":"Arjun Kapoor","email":"arjun.kapoor@promail.com","phone":"+91-9900887766","city":"Bengaluru","skills":["HubSpot","Salesforce","Google Analytics","SEMrush","LinkedIn Ads","Content Strategy"],"experience":[{"company":"TechStack Solutions","title":"Head of Marketing","start":"2019-03","end":"present","duration_months":61}],"education":[{"degree":"MBA Marketing","institution":"IIM Ahmedabad","year":2016}],"total_experience_years":8}',
    '{"full_name":"Sneha Reddy","email":"sneha.reddy@datamail.io","phone":"+91-9871234560","city":"Hyderabad","skills":["SQL","Python","pandas","Tableau","dbt","BigQuery","Airflow","Excel"],"experience":[{"company":"ShopNow India","title":"Senior Data Analyst","start":"2022-01","end":"present","duration_months":27}],"education":[{"degree":"B.Sc Statistics","institution":"Osmania University","year":2020}],"total_experience_years":4}',
    '{"full_name":"Kavita Nair","email":"kavita.nair@pmbox.in","phone":"+91-9944332211","city":"Pune","skills":["Jira","Figma","SQL","Mixpanel","A/B testing","Agile","Stakeholder Management"],"experience":[{"company":"PayEdge","title":"Senior Product Manager","start":"2021-06","end":"present","duration_months":34}],"education":[{"degree":"B.E. Electronics","institution":"COEP Pune","year":2018}],"total_experience_years":6}',
    '{"full_name":"Vikram Singh","email":"vikram.singh@devmail.io","phone":"+91-9811223344","city":"Noida","skills":["Kubernetes","Terraform","Jenkins","GitLab CI","Prometheus","Grafana","AWS","GCP"],"experience":[{"company":"InfraWave","title":"DevOps Lead","start":"2022-04","end":"present","duration_months":24}],"education":[{"degree":"B.Tech IT","institution":"AKTU Lucknow","year":2019}],"total_experience_years":5}',
    '{"full_name":"Rohit Gupta","email":"rohit.gupta@qamail.in","phone":"+91-9845678901","city":"Gurgaon","skills":["Selenium","Cypress","Playwright","Python","JIRA","TestRail","API testing","ISTQB-AL"],"experience":[{"company":"PayDirect","title":"QA Lead","start":"2021-09","end":"present","duration_months":31}],"education":[{"degree":"B.Tech CSE","institution":"MDU Rohtak","year":2018}],"total_experience_years":6}',
]

# ---------------------------------------------------------------------------
# Job requirements pool — feeds into QPK scoring (Feature 4)
# ---------------------------------------------------------------------------

JOB_REQUIREMENTS = [
    (
        "Role: Senior Backend Engineer | Company: FinScale (Series B fintech, Bengaluru)\n"
        "Requirements: 4+ years Python, strong in async/distributed systems, PostgreSQL/ClickHouse, "
        "Kubernetes experience mandatory. Nice to have: prior fintech or payments domain experience. "
        "Team: 8 engineers. Stack: FastAPI, PostgreSQL, Redis, AWS EKS. "
        "Responsibility: Own the transaction processing service (3M txns/day)."
    ),
    (
        "Role: Growth Marketing Manager | Company: SaaSify (bootstrapped, remote-first)\n"
        "Requirements: 5+ years B2B SaaS marketing, proven demand gen track record (500+ MQLs/mo), "
        "HubSpot power user, SEO experience, content marketing portfolio required. "
        "Budget ownership: up to $500K/year. Metrics: MQL, SQL, CAC, pipeline velocity. "
        "Nice to have: PLG experience, analyst relations."
    ),
    (
        "Role: Data Analyst — Revenue Analytics | Company: QuickCommerce Ltd. (D2C, Hyderabad)\n"
        "Requirements: 3+ years SQL (BigQuery or Redshift), Python for data wrangling, "
        "Tableau or Looker dashboards, experience with e-commerce funnel metrics (CTR, AOV, LTV). "
        "Bonus: dbt, cohort analysis, A/B test analysis. "
        "Deliverable: Own weekly revenue reporting and monthly growth forecasts."
    ),
    (
        "Role: Product Manager — Mobile | Company: PayRoute (fintech startup, Pune)\n"
        "Requirements: 4+ years PM experience, 2+ years in mobile apps, strong in user research, "
        "Figma for wireframing, SQL for self-serve analytics. Fintech or payments domain required. "
        "Owns: UPI and card payment flows (2M+ DAU). KPIs: activation rate, churn, NPS."
    ),
    (
        "Role: DevOps / Platform Engineer | Company: CloudOps India (IT services, Noida)\n"
        "Requirements: 4+ years DevOps, Kubernetes (CKA preferred), Terraform for IaC, "
        "experience with Jenkins or GitLab CI, Prometheus + Grafana for observability. "
        "Must have: multi-cloud (AWS + GCP). Responsibility: maintain 30+ microservices, "
        "99.9% uptime SLA, on-call rotation."
    ),
]

# ---------------------------------------------------------------------------
# Duplicate pool resume texts — the 3 most common resumes seen repeatedly
# (same candidate applying to multiple roles — triggers Rule 2)
# ---------------------------------------------------------------------------

DUPLICATE_RESUME_TEXTS = [
    RESUME_TEXTS[0],  # Priya Sharma — software engineer, most common
    RESUME_TEXTS[2],  # Sneha Reddy — data analyst
    RESUME_TEXTS[4],  # Kavita Nair — product manager
]


HIRINGCUBE_DATA = {
    "name": "HiringCube - ResumeAI",
    "slug": "hiringcube-resumeai",
    "description": (
        "High-volume resume parsing and scoring platform using Gemini. "
        "Processes 50K resumes/day via batch, 2K real-time API calls/day. "
        "4 extraction layers on Flash, QPK scoring on Pro. "
        "Key waste: Pro model thinking tokens on short structured JSON output; "
        "Flash features are simple extraction tasks suited for Flash-Lite."
    ),
    "role": "CTO & Co-founder",
    "company": "HiringCube.ai",
    "industry": "Recruitment / HR Tech",
    "monthly_ai_spend": "$3000-8000",
    "pain_point": (
        "Gemini Pro burns thinking tokens scoring resumes against job requirements but "
        "outputs short structured JSON — thinking cost exceeds output cost 3x. "
        "Flash extraction layers are simple enough for Flash-Lite at 80% lower cost."
    ),
    "plan": "pro",
    "prompt_logging": True,
    "daily_requests": 2000,
    "default_days": 7,
    "preto_api_key": "${PRETO_KEY_HIRINGCUBE}",
    "openai_api_key": "${GEMINI_API_KEY}",  # Gemini key stored in openai_api_key field
    "anthropic_api_key": "",
    "nvidia_api_key": "",
    "user_id_pool": [f"hc-user-{i:03d}" for i in range(1, 11)],
    "environment_distribution": {"production": 80, "staging": 20},
    "error_injection": {},
    "staging_off_peak_bias": False,
    "expected_recommendations": [
        {
            "type": "model_downgrade",
            "trigger": "gemini-2.5-flash for simple field extraction — Flash-Lite handles it at 80% lower cost",
            "min_savings_monthly": 800,
        },
        {
            "type": "thinking_token_waste",
            "trigger": "gemini-2.5-pro thinking tokens on short JSON output for QPK scoring",
            "min_savings_monthly": 400,
        },
        {
            "type": "context_caching",
            "trigger": "identical system prompt repeated across all requests per feature (4200 calls/day)",
            "min_savings_monthly": 300,
        },
        {
            "type": "duplicate_caching",
            "trigger": "15% duplicate rate — same resumes submitted across multiple job postings",
            "min_savings_monthly": 120,
        },
    ],
    "features": [
        # ── Feature 1: Resume Parsing — Contact Info ────────────────────────
        {
            "name": "Resume Parsing - Contact Info",
            "tag": "resume-parse-layer1",
            "provider": "gemini",
            "endpoint": "/chat/completions",
            "model": "gemini-2.5-flash",
            "weight": 25,
            "streaming": False,
            "temperature": 0.0,
            "max_tokens": 300,
            "system_prompt": (
                "You are a resume parser. Extract the following fields from the resume text below "
                "and return them as JSON: full_name, email, phone, address, city, state, country. "
                "If a field is not found, set it to null. Return ONLY valid JSON, no other text."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.15,
            "anti_patterns": [
                "Using gemini-2.5-flash for simple regex-level field extraction — Flash-Lite is sufficient",
                "Identical system prompt on every request is a context caching opportunity",
            ],
            "prompts": [
                {"content": "Resume text:\n\n{{resume_text}}", "is_duplicate_pool": False},
                # Duplicate pool: most-repeated resumes (same candidate, multiple roles)
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[0]}", "is_duplicate_pool": True},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[1]}", "is_duplicate_pool": True},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[2]}", "is_duplicate_pool": True},
            ],
            "variables": [
                {
                    "name": "resume_text",
                    "variable_type": "random_choice",
                    "config": {"values": RESUME_TEXTS},
                },
            ],
        },
        # ── Feature 2: Resume Parsing — Experience ──────────────────────────
        {
            "name": "Resume Parsing - Experience",
            "tag": "resume-parse-layer2",
            "provider": "gemini",
            "endpoint": "/chat/completions",
            "model": "gemini-2.5-flash",
            "weight": 25,
            "streaming": False,
            "temperature": 0.0,
            "max_tokens": 600,
            "system_prompt": (
                "You are a resume parser. Extract all work experience entries from the resume text "
                "below. For each entry, return: company_name, job_title, start_date, end_date, "
                "duration_months, description. Return as a JSON array. "
                "If no experience found, return an empty array."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.15,
            "anti_patterns": [
                "Using gemini-2.5-flash for structured list extraction — Flash-Lite handles it",
                "No content-change detection before re-parsing — same resume re-processed on every upload",
            ],
            "prompts": [
                {"content": "Resume text:\n\n{{resume_text}}", "is_duplicate_pool": False},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[0]}", "is_duplicate_pool": True},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[1]}", "is_duplicate_pool": True},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[2]}", "is_duplicate_pool": True},
            ],
            "variables": [
                {
                    "name": "resume_text",
                    "variable_type": "random_choice",
                    "config": {"values": RESUME_TEXTS},
                },
            ],
        },
        # ── Feature 3: Resume Parsing — Skills & Education ──────────────────
        {
            "name": "Resume Parsing - Skills & Education",
            "tag": "resume-parse-layer3",
            "provider": "gemini",
            "endpoint": "/chat/completions",
            "model": "gemini-2.5-flash",
            "weight": 25,
            "streaming": False,
            "temperature": 0.0,
            "max_tokens": 500,
            "system_prompt": (
                "You are a resume parser. Extract the following from the resume text below: "
                "skills (array of strings), certifications (array of objects with name and issuer), "
                "education (array of objects with degree, institution, year). Return as JSON."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.15,
            "anti_patterns": [
                "Three separate Flash parsing passes on the same resume text — could be one combined call",
                "Flash-Lite is sufficient for keyword extraction and list parsing tasks",
            ],
            "prompts": [
                {"content": "Resume text:\n\n{{resume_text}}", "is_duplicate_pool": False},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[0]}", "is_duplicate_pool": True},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[1]}", "is_duplicate_pool": True},
                {"content": f"Resume text:\n\n{DUPLICATE_RESUME_TEXTS[2]}", "is_duplicate_pool": True},
            ],
            "variables": [
                {
                    "name": "resume_text",
                    "variable_type": "random_choice",
                    "config": {"values": RESUME_TEXTS},
                },
            ],
        },
        # ── Feature 4: QPK Quality Scoring (Gemini Pro) ─────────────────────
        {
            "name": "QPK Quality Score",
            "tag": "qpk-scoring",
            "provider": "gemini",
            "endpoint": "/chat/completions",
            "model": "gemini-2.5-pro",
            "weight": 25,
            "streaming": False,
            "temperature": 0.1,
            "max_tokens": 8000,  # Pro thinking tokens consume 2000-5000 before output; 600 caused empty responses
            "system_prompt": (
                "You are an expert recruiter AI. Given the parsed resume data and job requirements "
                "below, provide a quality score (0-100) and detailed multi-dimensional analysis "
                "across these dimensions: technical_fit (0-100), experience_relevance (0-100), "
                "education_match (0-100), skill_coverage_pct (0-100), overall_qpk_score (0-100). "
                "For each dimension, provide a brief justification. Consider gaps carefully and "
                "reason through the evidence before scoring. Return as JSON."
            ),
            "duplicate_enabled": False,
            "duplicate_rate": 0.0,
            "anti_patterns": [
                "gemini-2.5-pro thinking tokens dominate cost for a short structured JSON output",
                "Multi-dimensional scoring prompt triggers extended thinking — output is <600 tokens but thinking can be 2000+",
                "Scoring against fixed job templates is cacheable — same job_requirements repeated across hundreds of candidates",
            ],
            "prompts": [
                {
                    "content": (
                        "Parsed resume:\n{{parsed_resume_json}}\n\n"
                        "Job requirements:\n{{job_requirements}}"
                    ),
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {
                    "name": "parsed_resume_json",
                    "variable_type": "random_choice",
                    "config": {"values": PARSED_RESUME_JSONS},
                },
                {
                    "name": "job_requirements",
                    "variable_type": "random_choice",
                    "config": {"values": JOB_REQUIREMENTS},
                },
            ],
        },
    ],
}


class Command(BaseCommand):
    """Load the HiringCube - ResumeAI Gemini persona."""

    help = "Load HiringCube - ResumeAI persona for Gemini resume parsing cost optimization demo"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing HiringCube persona before loading (DESTRUCTIVE)",
        )

    def handle(self, *args, **options):
        reset = options["reset"]

        if reset:
            deleted, _ = Persona.objects.filter(slug="hiringcube-resumeai").delete()
            if deleted:
                self.stdout.write(self.style.WARNING("Deleted existing HiringCube persona"))

        with transaction.atomic():
            persona = self._create_persona()

        self.stdout.write(
            self.style.SUCCESS(
                f"\n✅ Loaded persona: {persona.name} (slug: {persona.slug})\n"
                f"   Features: {persona.features.count()}\n"
                f"   Daily requests: {persona.daily_requests}\n"
                f"\nNext steps:\n"
                f"   1. Add PRETO_KEY_HIRINGCUBE + GEMINI_API_KEY to .env\n"
                f"      (run scripts/setup_workspaces.py, then add GEMINI_API_KEY manually)\n"
                f"   2. Estimate cost:  python manage.py estimate_cost hiringcube-resumeai --days 7\n"
                f"   3. Run simulation: python manage.py run_simulation hiringcube-resumeai --days 7\n"
                f"\nExpected recommendations:\n"
                f"   • Rule 20 (Flash→Flash-Lite): resume-parse-layer1/2/3 are simple extraction\n"
                f"   • Rule 22 (Thinking token waste): qpk-scoring Pro outputs short JSON, long thinking\n"
                f"   • Rule 23 (Context caching): identical system prompt on all requests per feature\n"
                f"   • Rule 2  (Duplicate caching): 15% dup rate on layer1/2/3 Flash features"
            )
        )

    def _create_persona(self) -> Persona:
        data = HIRINGCUBE_DATA
        persona, created = Persona.objects.update_or_create(
            slug=data["slug"],
            defaults={
                "name": data["name"],
                "description": data["description"],
                "role": data["role"],
                "company": data["company"],
                "industry": data["industry"],
                "monthly_ai_spend": data["monthly_ai_spend"],
                "pain_point": data["pain_point"],
                "plan": data["plan"],
                "prompt_logging": data["prompt_logging"],
                "daily_requests": data["daily_requests"],
                "default_days": data["default_days"],
                "preto_api_key": data["preto_api_key"],
                "openai_api_key": data["openai_api_key"],
                "anthropic_api_key": data.get("anthropic_api_key", ""),
                "nvidia_api_key": data.get("nvidia_api_key", ""),
                "user_id_pool": data["user_id_pool"],
                "environment_distribution": data["environment_distribution"],
                "error_injection": data["error_injection"],
                "staging_off_peak_bias": data.get("staging_off_peak_bias", False),
                "expected_recommendations": data.get("expected_recommendations", []),
            },
        )
        action = "Created" if created else "Updated"
        self.stdout.write(f"{action} persona: {persona.name}")

        for feat_data in data["features"]:
            feature, feat_created = Feature.objects.update_or_create(
                persona=persona,
                tag=feat_data["tag"],
                defaults={
                    "name": feat_data["name"],
                    "provider": feat_data["provider"],
                    "endpoint": feat_data["endpoint"],
                    "model": feat_data["model"],
                    "weight": feat_data["weight"],
                    "streaming": feat_data.get("streaming", False),
                    "temperature": feat_data.get("temperature"),
                    "max_tokens": feat_data.get("max_tokens"),
                    "system_prompt": feat_data.get("system_prompt", ""),
                    "duplicate_enabled": feat_data.get("duplicate_enabled", False),
                    "duplicate_rate": feat_data.get("duplicate_rate", 0.0),
                    "anti_patterns": feat_data.get("anti_patterns", []),
                    "error_injection": feat_data.get("error_injection", {}),
                },
            )
            feat_action = "Created" if feat_created else "Updated"
            self.stdout.write(f"  {feat_action} feature: {feature.tag}")

            # Recreate prompts
            feature.prompts.all().delete()
            for prompt_data in feat_data.get("prompts", []):
                PromptTemplate.objects.create(
                    feature=feature,
                    content=prompt_data["content"],
                    is_duplicate_pool=prompt_data.get("is_duplicate_pool", False),
                )

            # Recreate variables
            feature.variables.all().delete()
            for var_data in feat_data.get("variables", []):
                Variable.objects.create(
                    feature=feature,
                    name=var_data["name"],
                    variable_type=var_data["variable_type"],
                    config=var_data["config"],
                )

        return persona
