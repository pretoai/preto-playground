"""Management command to load the Ashish — SalesChat BFSI persona.

Creates the Ashish persona with 6 features simulating Indian BFSI (Banking, Financial
Services, Insurance) sales agent traffic. Designed to validate the PII masking pipeline
including Indian PII types (PAN, Aadhaar, IFSC) and the three-level rule hierarchy
(workspace default → document-type → feature-tag override).

Usage:
    python manage.py load_saleschat_persona [--reset] [--configure-workspace]

Prerequisites:
    - Workspace for this persona must exist in preto-api, OR use --configure-workspace
      to create it (requires PRETO_API_URL and PRETO_API_TOKEN env vars).
    - Phase 3.1 PII masking backend must be deployed for simulations to work end-to-end.

Workspace PII Rules Configured (3-level hierarchy):
    Level 1 (Workspace defaults): PAN, AADHAAR, PERSON_NAME, IN_MOBILE, EMAIL,
        IFSC, IN_ACCOUNT, PHONE → mask/redact; DATE → ignore; AMOUNT/ADDRESS → detect_only
    Level 2 (Document-type overrides): bank_statement, pan_card_verify, pan_card_classify,
        passport, aadhaar_card — each with entity-specific action overrides
    Level 3 (Feature-tag overrides): pan-verification → PAN=ignore
        (overrides doc-type rule to keep PAN visible for verification)
"""

import os

import httpx as http_requests
from django.core.management.base import BaseCommand
from django.db import transaction

from personas.models import Feature, Persona, PromptTemplate, Variable


# ---------------------------------------------------------------------------
# Persona data
# ---------------------------------------------------------------------------

ASHISH_DATA = {
    "name": "Ashish — SalesChat BFSI",
    "slug": "ashish-saleschat",
    "description": (
        "B2C AI sales agent for enterprise BFSI (India). "
        "Document classification, verification, and lead qualification via WhatsApp. "
        "Validates Indian PII masking pipeline and three-level rule hierarchy."
    ),
    "role": "AI Sales Agent — BFSI",
    "company": "SalesChat.pro",
    "industry": "BFSI (Banking, Financial Services, Insurance)",
    "monthly_ai_spend": "$800-1500",
    "pain_point": (
        "Handling sensitive Indian customer PII (PAN, Aadhaar, bank details) "
        "while complying with data protection regulations"
    ),
    "plan": "pro",
    "prompt_logging": True,
    "daily_requests": 200,
    "default_days": 7,
    "preto_api_key": "${PRETO_KEY_ASHISH}",
    "openai_api_key": "${OPENAI_API_KEY}",
    "anthropic_api_key": "",
    "nvidia_api_key": "",
    "user_id_pool": [
        "customer_hdfc_001",
        "customer_icici_002",
        "customer_sbi_003",
        "customer_axis_004",
        "customer_kotak_005",
    ],
    "environment_distribution": {"production": 85, "staging": 15},
    "error_injection": {},
    "staging_off_peak_bias": False,
    "expected_recommendations": [],
    "features": [
        # ---------------------------------------------------------------
        # Feature 1: Document Classification
        # ---------------------------------------------------------------
        {
            "name": "Document Classification",
            "tag": "doc-classify",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o",
            "weight": 25,
            "streaming": False,
            "temperature": 0.1,
            "max_tokens": 50,
            "system_prompt": (
                "You are a document classification agent for a financial services company "
                "in India. You receive text extracted from a customer-uploaded document. "
                "Identify the document type from: bank_statement, pan_card, aadhaar_card, "
                "passport, driving_license, voter_id, salary_slip, other. "
                "Respond with just the document type."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.15,
            "prompts": [
                {
                    "content": (
                        "Customer document text:\n\n"
                        "Name: {{indian_name}}\n"
                        "Account Number: {{bank_account}}\n"
                        "IFSC: {{ifsc_code}}\n"
                        "Bank: {{bank_name}}\n"
                        "Statement Period: {{date}} to {{date2}}\n"
                        "Opening Balance: ₹{{amount}}\n"
                        "Closing Balance: ₹{{amount2}}\n\n"
                        "Transactions:\n"
                        "{{date3}} - {{transaction_desc}} - ₹{{small_amount}}\n"
                        "{{date4}} - {{transaction_desc2}} - ₹{{small_amount2}}\n\n"
                        "Please classify this document."
                    ),
                    "document_type": "bank_statement",
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "Customer document text:\n\n"
                        "PERMANENT ACCOUNT NUMBER CARD\n"
                        "Name: {{indian_name}}\n"
                        "Father's Name: {{indian_name2}}\n"
                        "Date of Birth: {{date_of_birth}}\n"
                        "PAN: {{pan_number}}\n"
                        "Signature\n\n"
                        "Please classify this document."
                    ),
                    "document_type": "pan_card_classify",
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "Customer document text:\n\n"
                        "REPUBLIC OF INDIA\nPASSPORT\n"
                        "Surname: {{indian_last_name}}\n"
                        "Given Name(s): {{indian_first_name}}\n"
                        "Nationality: INDIAN\n"
                        "Date of Birth: {{date_of_birth}}\n"
                        "Place of Birth: {{indian_city}}\n"
                        "Passport No.: {{passport_number}}\n"
                        "Date of Issue: {{date}}\n"
                        "Date of Expiry: {{date2}}\n\n"
                        "Please classify this document."
                    ),
                    "document_type": "passport",
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "Customer document text:\n\n"
                        "GOVERNMENT OF INDIA\n"
                        "Aadhaar - Unique Identification Authority of India\n"
                        "Name: {{indian_name}}\n"
                        "DOB: {{date_of_birth}}\n"
                        "Gender: {{gender}}\n"
                        "Aadhaar Number: {{aadhaar_number}}\n"
                        "Address: {{indian_address}}\n\n"
                        "Please classify this document."
                    ),
                    "document_type": "aadhaar_card",
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {"name": "indian_name", "variable_type": "fake_indian_name", "config": {}},
                {"name": "indian_name2", "variable_type": "fake_indian_name", "config": {}},
                {"name": "indian_first_name", "variable_type": "fake_indian_name", "config": {"subtype": "first"}},
                {"name": "indian_last_name", "variable_type": "fake_indian_name", "config": {"subtype": "last"}},
                {"name": "pan_number", "variable_type": "pattern", "config": {"pattern": "[A-Z]{5}[0-9]{4}[A-Z]"}},
                {"name": "aadhaar_number", "variable_type": "pattern", "config": {"pattern": "[2-9][0-9]{3} [0-9]{4} [0-9]{4}"}},
                {"name": "bank_account", "variable_type": "pattern", "config": {"pattern": "[0-9]{12,14}"}},
                {"name": "ifsc_code", "variable_type": "pattern", "config": {"pattern": "[A-Z]{4}0[A-Z0-9]{6}"}},
                {"name": "passport_number", "variable_type": "pattern", "config": {"pattern": "[A-Z][0-9]{7}"}},
                {"name": "bank_name", "variable_type": "random_choice", "config": {"values": ["HDFC Bank", "ICICI Bank", "SBI", "Axis Bank", "Kotak Mahindra Bank"]}},
                {"name": "indian_city", "variable_type": "random_choice", "config": {"values": ["Mumbai", "Delhi", "Bangalore", "Pune", "Hyderabad", "Chennai", "Kolkata"]}},
                {"name": "indian_address", "variable_type": "random_choice", "config": {"values": ["42, MG Road, Andheri West, Mumbai - 400058", "15, Park Street, Kolkata - 700016", "8, Residency Road, Bangalore - 560025"]}},
                {"name": "gender", "variable_type": "random_choice", "config": {"values": ["Male", "Female"]}},
                {"name": "date_of_birth", "variable_type": "random_choice", "config": {"values": ["15/03/1985", "22/07/1990", "08/11/1978", "30/01/1995", "14/06/1982"]}},
                {"name": "date", "variable_type": "random_choice", "config": {"values": ["01/01/2026", "01/04/2025", "15/06/2025", "01/10/2025"]}},
                {"name": "date2", "variable_type": "random_choice", "config": {"values": ["31/03/2026", "30/06/2025", "30/09/2025", "31/12/2025"]}},
                {"name": "date3", "variable_type": "random_choice", "config": {"values": ["05/01/2026", "12/01/2026", "19/01/2026", "26/01/2026"]}},
                {"name": "date4", "variable_type": "random_choice", "config": {"values": ["02/02/2026", "09/02/2026", "16/02/2026", "23/02/2026"]}},
                {"name": "amount", "variable_type": "random_int", "config": {"min": 10000, "max": 500000}},
                {"name": "amount2", "variable_type": "random_int", "config": {"min": 10000, "max": 500000}},
                {"name": "small_amount", "variable_type": "random_int", "config": {"min": 500, "max": 50000}},
                {"name": "small_amount2", "variable_type": "random_int", "config": {"min": 500, "max": 50000}},
                {"name": "transaction_desc", "variable_type": "random_choice", "config": {"values": ["Salary Credit", "UPI Transfer", "ATM Withdrawal", "Online Purchase", "EMI Debit"]}},
                {"name": "transaction_desc2", "variable_type": "random_choice", "config": {"values": ["Utility Bill", "Salary Credit", "Online Purchase", "NEFT Transfer", "Cash Deposit"]}},
            ],
        },
        # ---------------------------------------------------------------
        # Feature 2: Document Verification
        # ---------------------------------------------------------------
        {
            "name": "Document Verification",
            "tag": "doc-verify",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o",
            "weight": 20,
            "streaming": False,
            "temperature": 0.1,
            "max_tokens": 100,
            "system_prompt": (
                "You are a document verification agent for a financial services company "
                "in India. You receive text extracted from a customer document. "
                "Verify the document meets the specified criteria. "
                "Respond with: PASS (meets criteria), FAIL (doesn't meet criteria), "
                "or UNCLEAR (cannot determine). Include a brief explanation."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.05,
            "prompts": [
                {
                    "content": (
                        "Verify this bank statement covers at least 3 months.\n\n"
                        "Document text:\n"
                        "Name: {{indian_name}}\n"
                        "Account: {{bank_account}}\n"
                        "Statement Period: {{date_start}} to {{date_end}}\n"
                        "Bank: {{bank_name}} (IFSC: {{ifsc_code}})\n\n"
                        "Transactions:\n"
                        "{{date1}} - Salary Credit - ₹{{salary_amount}}\n"
                        "{{date2}} - EMI Debit - ₹{{emi_amount}}\n\n"
                        "Does this statement cover at least 3 months?"
                    ),
                    "document_type": "bank_statement",
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    # L3 rule: pan-verification feature tag → PAN action=ignore
                    # This overrides the pan_card_verify doc-type rule
                    "content": (
                        "Verify this PAN card belongs to the applicant.\n\n"
                        "Applicant Name: {{indian_name}}\n"
                        "Applicant DOB: {{date_of_birth}}\n\n"
                        "Document text:\n"
                        "PAN: {{pan_number}}\n"
                        "Name: {{indian_name2}}\n"
                        "DOB: {{date_of_birth2}}\n\n"
                        "Does the PAN card match the applicant?"
                    ),
                    "document_type": "pan_card_verify",
                    "feature_tag_override": "pan-verification",
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "Verify this passport is valid (not expired).\n\n"
                        "Document text:\n"
                        "Name: {{indian_name}}\n"
                        "Passport No.: {{passport_number}}\n"
                        "Date of Issue: {{past_date}}\n"
                        "Date of Expiry: {{future_date}}\n"
                        "Nationality: INDIAN\n\n"
                        "Is this passport currently valid?"
                    ),
                    "document_type": "passport",
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {"name": "indian_name", "variable_type": "fake_indian_name", "config": {}},
                {"name": "indian_name2", "variable_type": "fake_indian_name", "config": {}},
                {"name": "pan_number", "variable_type": "pattern", "config": {"pattern": "[A-Z]{5}[0-9]{4}[A-Z]"}},
                {"name": "passport_number", "variable_type": "pattern", "config": {"pattern": "[A-Z][0-9]{7}"}},
                {"name": "bank_account", "variable_type": "pattern", "config": {"pattern": "[0-9]{12,14}"}},
                {"name": "ifsc_code", "variable_type": "pattern", "config": {"pattern": "[A-Z]{4}0[A-Z0-9]{6}"}},
                {"name": "bank_name", "variable_type": "random_choice", "config": {"values": ["HDFC Bank", "ICICI Bank", "SBI", "Axis Bank", "Kotak Mahindra Bank"]}},
                {"name": "date_of_birth", "variable_type": "random_choice", "config": {"values": ["15/03/1985", "22/07/1990", "08/11/1978"]}},
                {"name": "date_of_birth2", "variable_type": "random_choice", "config": {"values": ["15/03/1985", "22/07/1991", "08/11/1979"]}},
                {"name": "date_start", "variable_type": "random_choice", "config": {"values": ["01/01/2026", "01/10/2025", "01/07/2025"]}},
                {"name": "date_end", "variable_type": "random_choice", "config": {"values": ["31/03/2026", "31/12/2025", "30/09/2025"]}},
                {"name": "date1", "variable_type": "random_choice", "config": {"values": ["05/01/2026", "05/02/2026", "05/03/2026"]}},
                {"name": "date2", "variable_type": "random_choice", "config": {"values": ["01/02/2026", "01/03/2026", "01/04/2026"]}},
                {"name": "past_date", "variable_type": "random_choice", "config": {"values": ["15/06/2020", "22/11/2018", "08/03/2022"]}},
                {"name": "future_date", "variable_type": "random_choice", "config": {"values": ["15/06/2030", "22/11/2028", "08/03/2032"]}},
                {"name": "salary_amount", "variable_type": "random_int", "config": {"min": 30000, "max": 200000}},
                {"name": "emi_amount", "variable_type": "random_int", "config": {"min": 5000, "max": 50000}},
            ],
        },
        # ---------------------------------------------------------------
        # Feature 3: Lead Qualification Chat
        # ---------------------------------------------------------------
        {
            "name": "Lead Qualification Chat",
            "tag": "lead-qualify",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o-mini",
            "weight": 30,
            "streaming": True,
            "temperature": 0.7,
            "max_tokens": 200,
            "system_prompt": (
                "You are a friendly sales qualification agent for a lending company in India. "
                "You are chatting with a potential customer on WhatsApp. "
                "Ask relevant questions to qualify the lead: employment type, monthly income, "
                "loan amount needed, purpose. Be conversational and warm."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.20,
            "prompts": [
                {
                    "content": (
                        "Hi, I'm {{indian_name}}. I need a personal loan. "
                        "My PAN is {{pan_number}} and my mobile is {{indian_mobile}}."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "My name is {{indian_name}}, I work at {{indian_company}} "
                        "and my monthly salary is ₹{{salary_amount}}. "
                        "I need a loan of ₹{{loan_amount}} for {{loan_purpose}}. "
                        "My email is {{indian_email}}."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "Here are my details: Name: {{indian_name}}, "
                        "Aadhaar: {{aadhaar_number}}, PAN: {{pan_number}}, "
                        "Phone: {{indian_mobile}}, "
                        "Address: {{indian_address}}. Please process my application."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "My salary account is with {{bank_name}}, "
                        "account number {{bank_account}}, IFSC {{ifsc_code}}. "
                        "I've been banking there for {{years}} years. "
                        "My UPI ID is {{upi_id}}."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "I'm {{indian_name}} from {{indian_city}}. "
                        "My Voter ID is {{voter_id}}, PAN is {{pan_number}}, "
                        "Aadhaar is {{aadhaar_number}}, mobile {{indian_mobile}}, "
                        "email {{indian_email}}. "
                        "My annual income is ₹{{annual_income}} and I have an "
                        "existing EMI of ₹{{emi_amount}} per month."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {"name": "indian_name", "variable_type": "fake_indian_name", "config": {}},
                {"name": "pan_number", "variable_type": "pattern", "config": {"pattern": "[A-Z]{5}[0-9]{4}[A-Z]"}},
                {"name": "aadhaar_number", "variable_type": "pattern", "config": {"pattern": "[2-9][0-9]{3} [0-9]{4} [0-9]{4}"}},
                {"name": "indian_mobile", "variable_type": "pattern", "config": {"pattern": "[6-9][0-9]{9}"}},
                {"name": "voter_id", "variable_type": "pattern", "config": {"pattern": "[A-Z]{3}[0-9]{7}"}},
                {"name": "bank_account", "variable_type": "pattern", "config": {"pattern": "[0-9]{12,14}"}},
                {"name": "ifsc_code", "variable_type": "pattern", "config": {"pattern": "[A-Z]{4}0[A-Z0-9]{6}"}},
                {"name": "indian_email", "variable_type": "faker", "config": {"method": "email"}},
                {"name": "indian_company", "variable_type": "random_choice", "config": {"values": ["TCS", "Infosys", "Wipro", "HCL", "Tech Mahindra", "Reliance", "HDFC Bank"]}},
                {"name": "bank_name", "variable_type": "random_choice", "config": {"values": ["HDFC Bank", "ICICI Bank", "SBI", "Axis Bank", "Kotak Mahindra Bank"]}},
                {"name": "indian_city", "variable_type": "random_choice", "config": {"values": ["Mumbai", "Delhi", "Bangalore", "Pune", "Hyderabad", "Chennai", "Kolkata"]}},
                {"name": "indian_address", "variable_type": "random_choice", "config": {"values": ["42, MG Road, Andheri West, Mumbai - 400058", "15, Park Street, Kolkata - 700016", "8, Residency Road, Bangalore - 560025"]}},
                {"name": "upi_id", "variable_type": "random_choice", "config": {"values": ["rajesh.kumar@upi", "priya.sharma@paytm", "amit.patel@ybl", "sunita.singh@ibl"]}},
                {"name": "loan_purpose", "variable_type": "random_choice", "config": {"values": ["home renovation", "wedding", "education", "medical emergency", "debt consolidation"]}},
                {"name": "loan_amount", "variable_type": "random_choice", "config": {"values": ["5,00,000", "10,00,000", "15,00,000", "20,00,000", "50,00,000"]}},
                {"name": "salary_amount", "variable_type": "random_int", "config": {"min": 20000, "max": 200000}},
                {"name": "annual_income", "variable_type": "random_int", "config": {"min": 300000, "max": 2400000}},
                {"name": "emi_amount", "variable_type": "random_int", "config": {"min": 3000, "max": 50000}},
                {"name": "years", "variable_type": "random_int", "config": {"min": 1, "max": 15}},
            ],
        },
        # ---------------------------------------------------------------
        # Feature 4: Sales Follow-Up
        # ---------------------------------------------------------------
        {
            "name": "Sales Follow-Up",
            "tag": "sales-followup",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o-mini",
            "weight": 15,
            "streaming": True,
            "temperature": 0.6,
            "max_tokens": 150,
            "system_prompt": (
                "You are a follow-up agent for a lending company. "
                "Send a polite follow-up message to a lead who hasn't responded. "
                "Reference their application details without repeating full sensitive information."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.30,
            "prompts": [
                {
                    "content": (
                        "Send a follow-up to {{indian_name}} "
                        "(phone: {{indian_mobile}}, email: {{indian_email}}). "
                        "They applied for a ₹{{loan_amount}} personal loan 3 days ago "
                        "but haven't submitted their bank statement yet."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "{{indian_name}} (Aadhaar: {{aadhaar_number}}) has a loan "
                        "pre-approval expiring in 48 hours. "
                        "Send an urgent but polite reminder to complete the process. "
                        "Their mobile is {{indian_mobile}}."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {"name": "indian_name", "variable_type": "fake_indian_name", "config": {}},
                {"name": "indian_mobile", "variable_type": "pattern", "config": {"pattern": "[6-9][0-9]{9}"}},
                {"name": "aadhaar_number", "variable_type": "pattern", "config": {"pattern": "[2-9][0-9]{3} [0-9]{4} [0-9]{4}"}},
                {"name": "indian_email", "variable_type": "faker", "config": {"method": "email"}},
                {"name": "loan_amount", "variable_type": "random_choice", "config": {"values": ["5,00,000", "10,00,000", "15,00,000", "20,00,000"]}},
            ],
        },
        # ---------------------------------------------------------------
        # Feature 5: Customer Onboarding
        # ---------------------------------------------------------------
        {
            "name": "Customer Onboarding",
            "tag": "onboarding",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o-mini",
            "weight": 7,
            "streaming": False,
            "temperature": 0.4,
            "max_tokens": 200,
            "system_prompt": (
                "You are an onboarding assistant. "
                "Guide the customer through the KYC document collection process. "
                "Tell them which documents are still needed and what format is acceptable."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.10,
            "prompts": [
                {
                    "content": (
                        "Customer {{indian_name}} (ID: {{customer_id}}) has submitted: "
                        "PAN card ({{pan_number}}), Aadhaar card. "
                        "Still missing: bank statement (last 3 months), salary slip (last 3 months). "
                        "Generate a WhatsApp message asking them to submit the remaining documents."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": (
                        "Customer {{indian_name}} has completed all document submissions. "
                        "PAN: {{pan_number}}, Aadhaar: {{aadhaar_number}}, "
                        "Bank: {{bank_name}} (Account: {{bank_account}}). "
                        "Generate a welcome message confirming their onboarding is complete."
                    ),
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {"name": "indian_name", "variable_type": "fake_indian_name", "config": {}},
                {"name": "pan_number", "variable_type": "pattern", "config": {"pattern": "[A-Z]{5}[0-9]{4}[A-Z]"}},
                {"name": "aadhaar_number", "variable_type": "pattern", "config": {"pattern": "[2-9][0-9]{3} [0-9]{4} [0-9]{4}"}},
                {"name": "bank_account", "variable_type": "pattern", "config": {"pattern": "[0-9]{12,14}"}},
                {"name": "bank_name", "variable_type": "random_choice", "config": {"values": ["HDFC Bank", "ICICI Bank", "SBI", "Axis Bank"]}},
                {"name": "customer_id", "variable_type": "pattern", "config": {"pattern": "CUST_[0-9]{6}"}},
            ],
        },
        # ---------------------------------------------------------------
        # Feature 6: Generic Classification (No PII — control)
        # ---------------------------------------------------------------
        {
            "name": "Generic Classification",
            "tag": "generic-classify",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o-mini",
            "weight": 3,
            "streaming": False,
            "temperature": 0.2,
            "max_tokens": 30,
            "system_prompt": (
                "Classify the following customer query into one of these categories: "
                "loan_inquiry, complaint, account_query, document_request, general. "
                "Return only the category name."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.25,
            "prompts": [
                {
                    # Zero PII — validates that clean requests report 0 entities
                    "content": "I want to know about home loan interest rates. What are your current offers?",
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
                {
                    "content": "My EMI payment didn't go through last month. Can you check what happened?",
                    "document_type": None,
                    "feature_tag_override": None,
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [],
        },
    ],
}

# ---------------------------------------------------------------------------
# Workspace PII masking rule config (3-level hierarchy)
# ---------------------------------------------------------------------------

WORKSPACE_PII_CONFIG = {
    "guardrails_enabled": True,
    "guardrails_mode": "enforce",
    "guardrails_pii_enabled": True,
    "document_pii_masking_enabled": True,
    "prompt_logging_enabled": True,
    "pii_masking_template": "bfsi_india",
    # Level 1: Workspace default rules
    "workspace_rules": {
        "PAN": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.8},
        "AADHAAR": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.8},
        "PERSON_NAME": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.6},
        "IN_MOBILE": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.7},
        "EMAIL": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.8},
        "IFSC": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.8},
        "IN_ACCOUNT": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.7},
        "PHONE": {"action": "mask", "strategy": "redact", "confidence_threshold": 0.7},
        "DATE": {"action": "ignore"},
        "AMOUNT": {"action": "detect_only"},
        "ADDRESS": {"action": "detect_only"},
    },
    # Level 2: Document-type overrides
    "document_type_rules": {
        "bank_statement": {
            "IN_ACCOUNT": {"action": "mask", "strategy": "redact"},
            "IFSC": {"action": "mask", "strategy": "redact"},
            "AMOUNT": {"action": "mask", "strategy": "redact"},
            "DATE": {"action": "ignore"},
            "PERSON_NAME": {"action": "mask"},
        },
        "pan_card_verify": {
            "PAN": {"action": "ignore"},
            "PERSON_NAME": {"action": "mask"},
            "DATE": {"action": "mask"},
        },
        "pan_card_classify": {
            "PAN": {"action": "mask"},
            "PERSON_NAME": {"action": "mask"},
            "DATE": {"action": "mask"},
        },
        "passport": {
            "IN_PASSPORT": {"action": "mask"},
            "PERSON_NAME": {"action": "mask"},
            "DATE": {"action": "mask"},
        },
        "aadhaar_card": {
            "AADHAAR": {"action": "mask"},
            "PERSON_NAME": {"action": "mask"},
            "ADDRESS": {"action": "mask"},
        },
    },
    # Level 3: Feature-tag overrides
    "feature_tag_rules": {
        "pan-verification": {
            "PAN": {"action": "ignore"},
        },
    },
}


class Command(BaseCommand):
    """Load Ashish — SalesChat BFSI persona for PII masking + trace simulation."""

    help = (
        "Load Ashish — SalesChat BFSI persona for Phase 3.1 PII masking and "
        "request trace simulation testing"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing ashish-saleschat persona before loading (DESTRUCTIVE)",
        )
        parser.add_argument(
            "--configure-workspace",
            action="store_true",
            dest="configure_workspace",
            help=(
                "Configure PII masking rules in preto-api workspace via API. "
                "Requires PRETO_API_URL and PRETO_API_TOKEN env vars. "
                "The workspace must already exist (run scripts/setup_workspaces.py first), "
                "or create it first via POST /api/v1/workspaces/."
            ),
        )
        parser.add_argument(
            "--api-url",
            type=str,
            default=None,
            dest="api_url",
            help="preto-api base URL (default: PRETO_API_URL env var)",
        )

    def handle(self, *args, **options):
        reset = options["reset"]
        configure_workspace = options["configure_workspace"]

        if reset:
            deleted, _ = Persona.objects.filter(slug="ashish-saleschat").delete()
            if deleted:
                self.stdout.write(self.style.WARNING("Deleted existing ashish-saleschat persona"))

        with transaction.atomic():
            persona = self._create_persona()

        feature_count = persona.features.count()
        prompt_count = PromptTemplate.objects.filter(feature__persona=persona).count()
        variable_count = Variable.objects.filter(feature__persona=persona).count()

        self.stdout.write(
            self.style.SUCCESS(
                f"\n✅ Loaded persona: {persona.name} (slug: {persona.slug})\n"
                f"   Features:  {feature_count}\n"
                f"   Templates: {prompt_count}\n"
                f"   Variables: {variable_count}\n"
            )
        )

        if configure_workspace:
            self._configure_workspace(options)
        else:
            self.stdout.write(
                self.style.WARNING(
                    "\nWorkspace PII rules NOT configured (use --configure-workspace).\n"
                    "Manual setup required in preto-api:\n"
                    "  1. Run scripts/setup_workspaces.py to ensure workspace exists\n"
                    "  2. Enable PII masking: guardrails_pii_enabled=true\n"
                    "  3. Set guardrails_mode='enforce'\n"
                    "  4. Configure document-type rules for bfsi_india template\n"
                    "  5. Add feature-tag override: pan-verification → PAN=ignore\n"
                )
            )

    def _create_persona(self) -> Persona:
        data = ASHISH_DATA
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
                    "error_injection": feat_data.get("error_injection", {}),
                },
            )
            feat_action = "Created" if feat_created else "Updated"
            self.stdout.write(f"  {feat_action} feature: {feature.tag}")

            # Recreate prompts (delete first for idempotency)
            feature.prompts.all().delete()
            for prompt_data in feat_data.get("prompts", []):
                PromptTemplate.objects.create(
                    feature=feature,
                    content=prompt_data["content"],
                    is_duplicate_pool=prompt_data.get("is_duplicate_pool", False),
                    document_type=prompt_data.get("document_type"),
                    feature_tag_override=prompt_data.get("feature_tag_override"),
                )

            # Recreate variables (delete first for idempotency)
            feature.variables.all().delete()
            for var_data in feat_data.get("variables", []):
                Variable.objects.create(
                    feature=feature,
                    name=var_data["name"],
                    variable_type=var_data["variable_type"],
                    config=var_data["config"],
                )

        return persona

    def _configure_workspace(self, options: dict) -> None:
        """Configure workspace PII masking rules via preto-api."""
        # api_url = options.get("api_url") or os.environ.get("PRETO_API_URL", "https://api.preto.ai")
        api_url = "https://api.preto.ai"
        # api_token = os.environ.get("PRETO_API_TOKEN", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIyMyIsImV4cCI6MTc3NTU3MzE3OCwidHlwZSI6ImFjY2VzcyJ9.fDdt1YxesHnVjAwjnDrG2UMk5LQhFGoh0i-_eyF1vjE")
        api_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIyMyIsImV4cCI6MTc3NTU3MzE3OCwidHlwZSI6ImFjY2VzcyJ9.fDdt1YxesHnVjAwjnDrG2UMk5LQhFGoh0i-_eyF1vjE"
        if not api_token:
            self.stdout.write(
                self.style.ERROR(
                    "PRETO_API_TOKEN env var not set. Cannot configure workspace."
                )
            )
            return

        api_url = api_url.rstrip("/")
        headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        }

        # Look up workspace by name
        try:
            resp = http_requests.get(
                f"{api_url}/api/v1/workspaces",
                headers=headers,
                timeout=10,
                follow_redirects=True,
            )
            resp.raise_for_status()
            workspaces = resp.json()
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Failed to list workspaces: {e}"))
            return

        # Find workspace matching persona name / slug
        ws = None
        ws_name_candidates = ["Ashish", "SalesChat-BFSI-Demo", "SalesChat BFSI", "ashish-saleschat"]
        for candidate in ws_name_candidates:
            ws = next(
                (w for w in workspaces if w.get("name") == candidate or w.get("slug") == candidate),
                None,
            )
            if ws:
                break

        if not ws:
            self.stdout.write(
                self.style.WARNING(
                    "Workspace not found. Run scripts/setup_workspaces.py first to create it, "
                    "or create manually in preto-api admin. Skipping workspace configuration."
                )
            )
            return

        ws_id = ws["id"]
        self.stdout.write(f"Configuring workspace: {ws.get('name')} (id={ws_id})")

        # Headers with X-Workspace-Id so workspace-scoped endpoints target the right workspace
        ws_headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "X-Workspace-Id": str(ws_id),
        }

        # PUT /api/v1/guardrails/config — enable PII masking and document masking
        try:
            resp = http_requests.put(
                f"{api_url}/api/v1/guardrails/config",
                headers=ws_headers,
                json={
                    "pii_masking_enabled": WORKSPACE_PII_CONFIG["guardrails_pii_enabled"],
                    "document_pii_masking_enabled": WORKSPACE_PII_CONFIG["document_pii_masking_enabled"],
                    "pii_masking_template": WORKSPACE_PII_CONFIG["pii_masking_template"],
                },
                timeout=10,
                follow_redirects=True,
            )
            resp.raise_for_status()
            self.stdout.write("  ✓ Guardrail config updated (pii_masking_enabled, document_pii_masking_enabled)")
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  Failed to update guardrail config: {e}"))

        # POST /api/v1/workspaces/{ws_id}/pii/rules — one rule per level
        # Each rule uses PIIMaskingRuleCreate schema: {rule_level, scope_value, entity_rules}
        pii_rules_endpoint = f"{api_url}/api/v1/workspaces/{ws_id}/pii/rules"
        rules_to_create = []

        # Level 1: workspace default rules (scope_value=null)
        rules_to_create.append({
            "rule_level": "workspace",
            "scope_value": None,
            "entity_rules": WORKSPACE_PII_CONFIG["workspace_rules"],
        })

        # Level 2: one rule per document type (scope_value=doc_type_key)
        for doc_type, entity_rules in WORKSPACE_PII_CONFIG["document_type_rules"].items():
            rules_to_create.append({
                "rule_level": "document_type",
                "scope_value": doc_type,
                "entity_rules": entity_rules,
            })

        # Level 3: one rule per feature tag (scope_value=feature_tag)
        for feature_tag, entity_rules in WORKSPACE_PII_CONFIG["feature_tag_rules"].items():
            rules_to_create.append({
                "rule_level": "feature_tag",
                "scope_value": feature_tag,
                "entity_rules": entity_rules,
            })

        created = 0
        failed = 0
        for rule in rules_to_create:
            try:
                resp = http_requests.post(
                    pii_rules_endpoint,
                    headers=ws_headers,
                    json=rule,
                    timeout=10,
                    follow_redirects=True,
                )
                resp.raise_for_status()
                created += 1
            except Exception as e:
                failed += 1
                scope = rule.get("scope_value") or "workspace"
                self.stdout.write(
                    self.style.ERROR(f"  Failed to create {rule['rule_level']} rule ({scope}): {e}")
                )

        ws_rules = len(WORKSPACE_PII_CONFIG["workspace_rules"])
        doc_types = len(WORKSPACE_PII_CONFIG["document_type_rules"])
        feat_tags = len(WORKSPACE_PII_CONFIG["feature_tag_rules"])
        total = len(rules_to_create)

        if failed == 0:
            self.stdout.write(
                self.style.SUCCESS(
                    f"  ✓ PII masking rules configured ({created}/{total} rules):\n"
                    f"    Level 1 (workspace defaults):  {ws_rules} entity rules\n"
                    f"    Level 2 (document-type):        {doc_types} document types\n"
                    f"    Level 3 (feature-tag):          {feat_tags} feature-tag override(s)\n"
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"  ⚠️  PII rules: {created}/{total} created, {failed} failed. "
                    f"Check errors above."
                )
            )
