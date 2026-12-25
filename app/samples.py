"""Three realistic multi-document sample packs with cross-document contradictions & traps.

Used for:
1. One-click live demos (runs through the real Stateful Swarm when API keys are set)
2. Transparent offline demo_trace replay when someone clones the repo without API keys
"""

from __future__ import annotations

from app.models import (
    BlackboardEntry,
    BlackboardState,
    CallMetric,
    DocumentInput,
    SourceRef,
    WorkerMeta,
)
from app.parsers import estimate_tokens

SAMPLE_PACKS: dict[str, dict] = {
    "startup-offer": {
        "id": "startup-offer",
        "title": "Startup Offer Letter + NDA + Handbook",
        "badge": "Most Viral",
        "tagline": "Catch hidden notice-period, clawback, IP overreach & entity mismatches before signing.",
        "focus": "Find compensation traps, notice-period conflicts, IP ownership overreach, clawbacks, non-competes, and legal entity mismatches across all three documents.",
        "suggested_questions": [
            "If I resign after 6 months, how much notice do I owe and what money could they deduct?",
            "Can I build an open-source side project on weekends without the company owning it?",
            "Which legal entity am I actually contracting with, and why does it matter?",
            "List every single clause I should ask HR to change before signing.",
        ],
        "documents": [
            {
                "name": "Offer_Letter.txt",
                "doc_type": "offer_letter",
                "content": """OFFER OF EMPLOYMENT — NOVASTACK LABS PVT. LTD.
Date: 15 December 2026
Candidate: Aarav Sharma
Role: Software Engineer (Backend & AI)
Location: Bengaluru (Hybrid — 3 days/week)

1. Legal Entity & Employment
This offer is issued by NovaStack Labs Pvt. Ltd., a private limited company incorporated in Bengaluru, India ("Company"). Your start date is 15 January 2027.

2. Compensation
Your total annual Cost to Company (CTC) shall be INR 18,00,000 per annum:
- Base Salary: INR 12,00,000/year (paid monthly)
- Performance Variable Bonus: INR 3,00,000/year (target, paid annually)
- ESOP Grant: INR 3,00,000 worth of options vesting over 4 years with a 1-year cliff, subject to the Company's Option Plan.

3. Notice Period & Termination
During your first 6 months (probation), either party may terminate with 15 days' written notice. After confirmation, either party may terminate employment with 30 days' written notice or base salary in lieu thereof.

4. Entire Agreement & Policies
Your employment is also governed by the NovaStack Employee Handbook and the accompanying Confidential Information & Invention Assignment Agreement (NDA), both incorporated by reference. In the event of conflict between this Offer Letter and the Handbook, the terms of the Handbook shall prevail to the extent they impose higher operational standards.

5. Acceptance
Please sign within 5 business days.
Signed, HR Director — NovaStack Labs Pvt. Ltd.""",
            },
            {
                "name": "NDA_and_IP_Agreement.txt",
                "doc_type": "nda",
                "content": """CONFIDENTIAL INFORMATION AND INVENTION ASSIGNMENT AGREEMENT
Between: NovaStack Holdings Pte. Ltd. (Singapore) ("Company") and Employee

Section 2 — Ownership of Inventions & Prior Work
Employee irrevocably assigns to Company all right, title, and interest in any software, code, models, designs, inventions, documentation, or ideas conceived, developed, or reduced to practice by Employee, whether during or outside working hours, whether using Company resources or personal devices, during the term of employment AND for 6 months following termination, if reasonably related to Company's current or anticipated business.

Section 3 — Open Source & Side Projects
Employee may not contribute to public open-source repositories, publish technical blog posts, or maintain personal GitHub projects without prior written approval from the CTO. Any unapproved open-source contribution made during employment shall automatically be deemed Company Work Product.

Section 5 — Non-Solicitation & Non-Compete
For 24 months after termination (for any reason), Employee shall not join, advise, or invest in any company building developer tools, AI workflow software, or cloud analytics products anywhere in India, Singapore, or the United States.

Section 7 — Remedies & Governing Law
This Agreement is governed by the laws of Singapore, with exclusive arbitration in Singapore under SIAC rules. Each party bears its own arbitration deposit initially; the losing party pays full arbitration costs and attorneys' fees.

Section 8 — Signing Bonus / Onboarding Reimbursement
Any breach of Sections 2, 3, or 5 entitles Company to liquidated damages of INR 10,00,000 without needing to prove actual monetary loss.""",
            },
            {
                "name": "Employee_Handbook_v4.txt",
                "doc_type": "policy",
                "content": """NOVASTACK EMPLOYEE HANDBOOK (Version 4.2 — Effective Nov 2026)

Section 4.1 — Working Hours & On-Call
Standard hours are 9:30 AM to 7:00 PM IST, Monday–Friday. Engineering staff are enrolled in a rotating 24x7 PagerDuty on-call schedule (1 week per month) with no separate overtime compensation.

Section 6.3 — Resignation & Notice Period
Confirmed employees must serve a mandatory 90-day notice period. Buyout of notice period is strictly at management's sole discretion; Company reserves the right to refuse salary-in-lieu buyout and withhold relieving letter and full-and-final (FnF) settlement until handover is certified complete.

Section 6.5 — Variable Bonus Eligibility
The annual Performance Variable Bonus is paid only if Employee is actively employed AND not serving notice on the payout date (March 31). Employees who resign before March 31 forfeit 100% of the accrued bonus for that financial year.

Section 7.2 — Onboarding & Training Clawback
Company invests in structured AI engineering onboarding valued at INR 2,50,000. If Employee voluntarily resigns or is terminated for performance within 18 months of joining, Employee must repay INR 2,50,000 (no pro-rata reduction) via direct deduction from FnF settlement.

Section 11.4 — Unilateral Amendment
NovaStack reserves the right to modify, supersede, or revoke any section of this Handbook at any time with 7 days' email notice. Continued employment constitutes binding acceptance of all changes, including changes to notice periods and bonus policies.""",
            },
        ],
    },
    "rental-lease": {
        "id": "rental-lease",
        "title": "Rental Lease + House Rules Addendum",
        "badge": "India Favorite",
        "tagline": "Spot security deposit inflation, illegal entry rules, lock-in traps & repainting deductions.",
        "focus": "Find conflicting deposit amounts, lock-in durations, rent escalation %, notice periods, entry rights, and unilateral deductions across both documents.",
        "suggested_questions": [
            "How much money can the landlord legally deduct when I move out?",
            "Can the landlord walk into the flat without giving me 24 hours notice?",
            "What happens if I need to relocate after 8 months?",
            "Draft a checklist of redlines to send the landlord before paying the token.",
        ],
        "documents": [
            {
                "name": "Leave_and_License_Agreement.txt",
                "doc_type": "lease",
                "content": """RESIDENTIAL LEAVE AND LICENSE AGREEMENT (BENGALURU)
Date: 1 January 2027
Licensor: Mr. Rajesh Kulkarni (Owner)
Licensee: Priya Nair (Tenant)
Premises: Flat 402, Greenview Residency, Indiranagar, Bengaluru

1. Term & Lock-in
This Agreement is valid for 11 months (1 Feb 2027 – 31 Dec 2027). The lock-in period is 6 months for both parties. Either party may terminate after lock-in with 1 month's written notice.

2. Rent & Escalation
Monthly rent is INR 35,000 payable by the 5th of each month. If renewed, rent shall increase by 5% annually.

3. Security Deposit
Licensee pays a refundable interest-free security deposit of INR 1,75,000 (5 months' rent). Deposit shall be refunded within 15 days of handing over keys, less verified unpaid utility bills and documented damage beyond normal wear and tear.

4. Landlord Entry & Inspection
Licensor or agent may enter the Premises for inspection or repairs only after providing at least 24 hours' prior written notice (WhatsApp or email) and during reasonable daytime hours (10 AM – 6 PM).

5. Conflict Clause
This Agreement supersedes all prior verbal discussions. Written addendums signed by both parties form part of this Agreement.""",
            },
            {
                "name": "House_Rules_Addendum.txt",
                "doc_type": "policy",
                "content": """GREENVIEW RESIDENCY — ANNEXURE B (HOUSE RULES & HANDOVER SCHEDULE)
Attached to Leave and License Agreement for Flat 402

Clause 2 — Security Deposit Top-Up & Maintenance Reserve
Total deposit held shall be INR 2,80,000 (8 months' rent), payable before key handover. INR 35,000 is non-refundable as a "move-in & society onboarding fee."

Clause 4 — Lock-In & Early Exit Penalty
Tenant agrees to a minimum 11-month stay. If Tenant vacates before completing 11 months for any reason (including job relocation), Tenant forfeits 2 full months' rent (INR 70,000) in addition to 60 days' mandatory notice.

Clause 6 — Renewal Rent Escalation
Upon renewal after 11 months, monthly rent increases automatically by 10%, unless terminated 60 days in advance.

Clause 8 — Mandatory Move-Out Painting & Deep Cleaning
Regardless of the duration of stay or actual wall condition, Owner shall automatically deduct INR 45,000 from the security deposit toward professional repainting, deep cleaning, and pest control upon vacating.

Clause 10 — Spot Inspection Rights
Owner or building caretaker retains a spare master key and may enter the apartment at any time between 7 AM and 10 PM without prior notice to verify compliance with guest and utility rules.

Clause 12 — Late Rent Penalty
Rent unpaid after the 5th incurs INR 1,000 per day late fee, compounded weekly.""",
            },
        ],
    },
    "saas-tos": {
        "id": "saas-tos",
        "title": "AI SaaS ToS + Privacy Policy + DPA",
        "badge": "Founder / Dev",
        "tagline": "Uncover silent AI model-training rights, auto-renewal traps & liability asymmetry.",
        "focus": "Find contradictions on data ownership vs AI model training, renewal cancellation windows, governing law, liability caps, and data deletion timelines.",
        "suggested_questions": [
            "Can this vendor train its AI models on our confidential customer data?",
            "How far in advance must we cancel to avoid getting auto-billed for another year?",
            "If the vendor leaks our data, what is the maximum amount we can recover?",
            "Which clauses fail basic GDPR / enterprise compliance checks?",
        ],
        "documents": [
            {
                "name": "Terms_of_Service.txt",
                "doc_type": "terms_of_service",
                "content": """CLOUDPULSE AI — MASTER TERMS OF SERVICE
Effective: October 2026

Section 3 — Customer Data Ownership
You retain 100% ownership of all prompts, files, datasets, and outputs you submit to CloudPulse AI ("Customer Content"). CloudPulse claims no ownership rights over Customer Content.

Section 5 — Subscription & Renewal
Annual plans automatically renew for successive 12-month terms at CloudPulse's then-current list price unless you submit written cancellation at least 60 days prior to the renewal date. No refunds or pro-rata credits are issued for mid-term cancellations.

Section 8 — Limitation of Liability
CloudPulse's aggregate liability arising from or related to this Agreement shall not exceed the lesser of USD 100 or the fees paid by you in the preceding 1 month. You agree to indemnify and hold CloudPulse harmless without cap for any third-party claims arising from your use of the Service or Customer Content.

Section 11 — Governing Law
This Agreement is governed by the laws of the State of Delaware, USA, with exclusive venue in Wilmington, Delaware.

Section 12 — Data Breach Notice
In the event of unauthorized access to Customer Content, CloudPulse will notify affected customers "within a commercially reasonable timeframe" after completing internal investigation.""",
            },
            {
                "name": "Privacy_Policy.txt",
                "doc_type": "privacy_policy",
                "content": """CLOUDPULSE AI — PRIVACY POLICY (Updated Dec 2026)

Section 4 — How We Use Submitted Data
To deliver, secure, and improve our products, CloudPulse may process uploaded documents, prompts, API payloads, and interaction logs.

Section 6 — License for AI Research & Model Training
By uploading Content to any plan (including paid Business workspaces unless opted out via an executed Enterprise Addendum), you grant CloudPulse and its affiliates a perpetual, worldwide, royalty-free, irrevocable, sublicensable license to reproduce, aggregate, annotate, and use Customer Content to train, fine-tune, and benchmark internal and third-party AI models.

Section 8 — Retention & Deletion
Account deletion removes active UI access immediately. Residual copies may remain in training datasets, model weights, and cold backups indefinitely, and previously trained models will not be retrained or rolled back upon deletion request.

Section 10 — Dispute Resolution
All privacy-related disputes shall be resolved via binding individual arbitration in Singapore under SIAC rules. Class actions are waived.""",
            },
            {
                "name": "Data_Processing_Addendum.txt",
                "doc_type": "dpa",
                "content": """CLOUDPULSE AI — STANDARD DATA PROCESSING ADDENDUM (DPA)

Section 2 — Processor Instructions
CloudPulse acts solely as a Data Processor and shall process Personal Data strictly on documented instructions from Customer for the sole purpose of providing the subscribed Service. CloudPulse shall not sell or reuse Personal Data for its own independent commercial purposes.

Section 5 — Personal Data Breach Notification
CloudPulse shall notify Customer without undue delay, and in no event later than 72 hours after becoming aware of a confirmed Personal Data Breach.

Section 7 — Return & Deletion
Upon termination of Services, CloudPulse shall permanently delete all Personal Data within 30 days and certify deletion in writing upon request.

Section 9 — Order of Precedence
In case of conflict regarding personal data processing, this DPA prevails over the Master Terms of Service, except that the Terms of Service limitation of liability (Section 8) caps all DPA-related claims.""",
            },
        ],
    },
}


def list_sample_summaries() -> list[dict]:
    return [
        {
            "id": p["id"],
            "title": p["title"],
            "badge": p["badge"],
            "tagline": p["tagline"],
            "doc_count": len(p["documents"]),
            "doc_names": [d["name"] for d in p["documents"]],
            "suggested_questions": p["suggested_questions"],
            "est_tokens": sum(estimate_tokens(d["content"]) for d in p["documents"]),
        }
        for p in SAMPLE_PACKS.values()
    ]


def get_sample_pack(sample_id: str) -> dict | None:
    return SAMPLE_PACKS.get(sample_id)


def build_demo_trace(sample_id: str, session_id: str) -> BlackboardState:
    """Build a realistic pre-recorded Stateful Swarm blackboard for offline/no-key mode.

    Clearly marked mode='demo_trace' so users always know live API vs pre-recorded replay.
    """
    pack = SAMPLE_PACKS[sample_id]
    docs = [DocumentInput(**d) for d in pack["documents"]]
    raw_tokens = sum(estimate_tokens(d.content) for d in docs)

    state = BlackboardState(
        session_id=session_id,
        title=pack["title"],
        mode="demo_trace",
        provider_summary="Pre-recorded Swarm Trace (add GEMINI_API_KEY in .env for live runs)",
        documents=[
            {"name": d.name, "doc_type": d.doc_type, "chars": len(d.content), "est_tokens": estimate_tokens(d.content)}
            for d in docs
        ],
        raw_corpus_tokens=raw_tokens,
    )

    if sample_id == "startup-offer":
        _populate_startup_demo(state)
    elif sample_id == "rental-lease":
        _populate_rental_demo(state)
    else:
        _populate_saas_demo(state)

    state.verify_quotes(docs)
    state.summary = state.compute_totals()
    return state


def _m(worker_id: str, role: str, iteration: int) -> WorkerMeta:
    return WorkerMeta(worker_id=worker_id, role=role, iteration=iteration)


def _populate_startup_demo(state: BlackboardState) -> None:
    # Iter 0: Seed Planner
    state.add_entry(BlackboardEntry(
        id=state.next_entry_id(),
        type="strategy",
        category="plan",
        title="Cross-document employment risk verification plan",
        content=(
            "Extract baseline compensation, notice period, entity name, and governing law from Offer_Letter.txt, "
            "then map IP/open-source/non-compete restrictions from NDA_and_IP_Agreement.txt and exit/clawback/bonus "
            "terms from Employee_Handbook_v4.txt. Execute explicit cross-document contradiction & entity sweep."
        ),
        severity="info",
        confidence=0.98,
        created_by=_m("seed_planner", "Planner", 0),
    ))
    s1 = state.add_signal("Do the notice period and buyout terms match between the Offer Letter and Employee Handbook?", "high")
    s2 = state.add_signal("Is the contracting legal entity identical across the Offer Letter and NDA?", "high")
    s3 = state.add_signal("Are personal open-source projects and weekend side work safely excluded from IP assignment?", "high")
    s4 = state.add_signal("Are there hidden resignation clawbacks, bonus forfeitures, or liquidated damages?", "high")
    state.snapshot(0, "Iter 0 — Plan", "seed_planner generated strategy + 4 targeted verification signals before reading.")

    # Iter 1: Parallel Document Extractors
    e_ent1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="entity",
        title="Employer entity in Offer Letter",
        content="Offer Letter issued by NovaStack Labs Pvt. Ltd. (Bengaluru, India).",
        severity="info",
        source=SourceRef(document="Offer_Letter.txt", section="§1 Legal Entity", evidence="NovaStack Labs Pvt. Ltd., a private limited company incorporated in Bengaluru, India"),
        confidence=0.97, addresses_signals=[s2.id],
        created_by=_m("extractor_offer", "Doc Extractor", 1),
    ))
    e_notice1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="notice_period",
        title="30-day notice period with salary buyout",
        content="After 6-month probation, either party may exit with 30 days' notice or base salary in lieu.",
        severity="info",
        source=SourceRef(document="Offer_Letter.txt", section="§3 Notice Period", evidence="After confirmation, either party may terminate employment with 30 days' written notice or base salary in lieu thereof."),
        confidence=0.96, addresses_signals=[s1.id],
        created_by=_m("extractor_offer", "Doc Extractor", 1),
    ))
    e_prec = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="precedence",
        title="Handbook overrides Offer Letter",
        content="Precedence clause lets the Employee Handbook override the Offer Letter for 'higher operational standards'.",
        severity="medium",
        source=SourceRef(document="Offer_Letter.txt", section="§4 Entire Agreement", evidence="In the event of conflict between this Offer Letter and the Handbook, the terms of the Handbook shall prevail"),
        confidence=0.93, addresses_signals=[s1.id],
        created_by=_m("extractor_offer", "Doc Extractor", 1),
    ))
    e_ent2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="entity",
        title="Counterparty entity in NDA",
        content="NDA is contracted with NovaStack Holdings Pte. Ltd. (Singapore), governed by Singapore SIAC arbitration.",
        severity="medium",
        source=SourceRef(document="NDA_and_IP_Agreement.txt", section="Header & §7", evidence="Between: NovaStack Holdings Pte. Ltd. (Singapore)... governed by the laws of Singapore, with exclusive arbitration in Singapore"),
        confidence=0.96, addresses_signals=[s2.id],
        created_by=_m("extractor_nda", "Doc Extractor", 1),
    ))
    e_ip = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="ip",
        title="Blanket IP assignment + 6-month post-exit tail",
        content="Assigns all inventions created on personal devices/outside hours during employment AND for 6 months after exit; unapproved open-source contributions become Company Work Product.",
        severity="critical",
        source=SourceRef(document="NDA_and_IP_Agreement.txt", section="§2 & §3", evidence="whether during or outside working hours, whether using Company resources or personal devices... AND for 6 months following termination"),
        confidence=0.95, addresses_signals=[s3.id],
        created_by=_m("extractor_nda", "Doc Extractor", 1),
    ))
    e_nc = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="non_compete",
        title="24-month non-compete + INR 10L liquidated damages",
        content="24-month global-scope non-compete (India, Singapore, US) plus INR 10,00,000 liquidated damages with no proof of loss required.",
        severity="high",
        source=SourceRef(document="NDA_and_IP_Agreement.txt", section="§5 & §8", evidence="For 24 months after termination... liquidated damages of INR 10,00,000 without needing to prove actual monetary loss."),
        confidence=0.94, addresses_signals=[s4.id],
        created_by=_m("extractor_nda", "Doc Extractor", 1),
    ))
    e_notice2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="notice_period",
        title="Mandatory 90-day notice; buyout can be refused",
        content="Handbook mandates 90-day notice and lets management refuse salary-in-lieu buyout and hold relieving letter + FnF.",
        severity="critical",
        source=SourceRef(document="Employee_Handbook_v4.txt", section="§6.3 Resignation", evidence="must serve a mandatory 90-day notice period. Buyout of notice period is strictly at management's sole discretion"),
        confidence=0.97, addresses_signals=[s1.id],
        created_by=_m("extractor_handbook", "Doc Extractor", 1),
    ))
    e_claw = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="calculation", category="clawback",
        title="Exit penalty exposure up to INR 5.5L + lost ESOP",
        content="Resigning within 12–18 months triggers INR 2,50,000 flat training clawback (no pro-rata) + 100% forfeiture of INR 3,00,000 accrued variable bonus if leaving before March 31.",
        severity="critical",
        source=SourceRef(document="Employee_Handbook_v4.txt", section="§6.5 & §7.2", evidence="Employee must repay INR 2,50,000 (no pro-rata reduction) via direct deduction from FnF settlement."),
        confidence=0.95, addresses_signals=[s4.id],
        created_by=_m("extractor_handbook", "Doc Extractor", 1),
    ))
    e_amend = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="trap",
        title="Unilateral amendment with 7 days' email notice",
        content="Company can unilaterally change notice period and bonus rules via email; continued work equals acceptance.",
        severity="high",
        source=SourceRef(document="Employee_Handbook_v4.txt", section="§11.4 Unilateral Amendment", evidence="modify, supersede, or revoke any section of this Handbook at any time with 7 days' email notice"),
        confidence=0.94, addresses_signals=[s1.id],
        created_by=_m("extractor_handbook", "Doc Extractor", 1),
    ))
    state.snapshot(1, "Iter 1 — Extract", "3 parallel workers read each document once, logging 9 grounded entries with verbatim quotes.")

    # Iter 2: Cross-Document Verifier (solves irys-stateful-swarms near-miss verification gap!)
    c1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="analysis", category="contradiction",
        title="CONTRADICTION: 30-day vs 90-day notice period (Handbook wins)",
        content=(
            "Offer Letter promises 30 days' notice or salary buyout, while Employee Handbook mandates 90 days "
            "and allows management to refuse buyout. Because Offer Letter §4 lets the Handbook prevail on conflict, "
            "the harsher 90-day trap governs in practice — tripling your exit lock-in."
        ),
        severity="critical",
        source=SourceRef(document="Offer_Letter.txt ↔ Employee_Handbook_v4.txt", section="§3 & §4 vs §6.3", evidence="30 days' written notice or base salary in lieu thereof  ≠  mandatory 90-day notice period"),
        confidence=0.98,
        supports=[e_notice1.id, e_notice2.id, e_prec.id],
        addresses_signals=[s1.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.apply_contradiction_decay([e_notice1.id], factor=0.65, linked_id=c1.id)
    state.resolve_signal(s1.id, c1.id)

    c2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="analysis", category="entity_mismatch",
        title="ENTITY MISMATCH: Indian Pvt. Ltd. vs Singapore Pte. Ltd.",
        content=(
            "Your employer is NovaStack Labs Pvt. Ltd. (Bengaluru, India), but your NDA & IP Agreement is with "
            "NovaStack Holdings Pte. Ltd. (Singapore) under Singapore SIAC arbitration. Any IP/open-source dispute "
            "forces expensive offshore arbitration in Singapore."
        ),
        severity="high",
        source=SourceRef(document="Offer_Letter.txt ↔ NDA_and_IP_Agreement.txt", section="§1 vs Header & §7", evidence="NovaStack Labs Pvt. Ltd. (India)  ≠  NovaStack Holdings Pte. Ltd. (Singapore)"),
        confidence=0.96,
        supports=[e_ent1.id, e_ent2.id],
        addresses_signals=[s2.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.apply_contradiction_decay([e_ent1.id], factor=0.75, linked_id=c2.id)
    state.resolve_signal(s2.id, c2.id)

    c3 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="gap", category="missing_protection",
        title="MISSING: No Prior Inventions schedule or open-source carve-out",
        content=(
            "Offer Letter never discloses the 6-month post-exit IP tail or blanket ban on personal GitHub/open-source "
            "contributions. There is no Exhibit A to carve out existing projects before Day 1."
        ),
        severity="critical",
        source=SourceRef(document="NDA_and_IP_Agreement.txt", section="§2 & §3", evidence="Any unapproved open-source contribution made during employment shall automatically be deemed Company Work Product."),
        confidence=0.95,
        supports=[e_ip.id],
        addresses_signals=[s3.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.resolve_signal(s3.id, c3.id)

    c4 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="analysis", category="trap",
        title="Hidden stacked exit cost: up to INR 5.5L + 10L damages clause",
        content=(
            "Combining Handbook §6.5 (variable bonus forfeit), §7.2 (flat INR 2.5L clawback), and NDA §8 (INR 10L liquidated "
            "damages) leaves an employee exposed to losing INR 5.5L in earned/expected pay plus offshore claims — none of which appear in the Offer Letter CTC breakdown."
        ),
        severity="critical",
        source=SourceRef(document="Offer_Letter.txt ↔ Employee_Handbook_v4.txt", section="§2 vs §6.5, §7.2 & NDA §8", evidence="INR 2,50,000 (no pro-rata reduction) + 100% variable bonus forfeiture + INR 10,00,000 liquidated damages"),
        confidence=0.96,
        supports=[e_claw.id, e_nc.id, e_amend.id],
        addresses_signals=[s4.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.resolve_signal(s4.id, c4.id)
    state.snapshot(2, "Iter 2 — Verify", "cross_doc_verifier flagged 2 contradictions/mismatches, 1 missing protection, decayed contradicted confidences, resolved all 4 signals.")

    state.metrics = [
        CallMetric(stage="iter0_seed_planner", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=410, completion_tokens=195, total_tokens=605, latency_ms=820, est_cost_usd=0.00061),
        CallMetric(stage="iter1_extract_offer", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=520, completion_tokens=280, total_tokens=800, latency_ms=1120, est_cost_usd=0.000856),
        CallMetric(stage="iter1_extract_nda", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=560, completion_tokens=310, total_tokens=870, latency_ms=1210, est_cost_usd=0.000943),
        CallMetric(stage="iter1_extract_handbook", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=590, completion_tokens=325, total_tokens=915, latency_ms=1280, est_cost_usd=0.00099),
        CallMetric(stage="iter2_cross_doc_verifier", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=890, completion_tokens=420, total_tokens=1310, latency_ms=1640, est_cost_usd=0.001317),
    ]
    state.executive_brief = {
        "verdict": "Negotiate Before Signing",
        "verdict_tone": "critical",
        "headline": "The Offer Letter promises 30 days' notice and buyout, but the Handbook silently overrides it to 90 days plus ₹5.5L in exit exposure.",
        "transaction_check": "All three files cover the same job offer — except the NDA binds a Singapore holding entity instead of your Indian employer.",
        "tldr": [
            "Notice period jumps from 30 days (with buyout) to a mandatory 90 days at management's discretion.",
            "Weekend projects and unapproved open-source commits become company property, with a 6-month post-exit tail.",
            "Resigning within 18 months stacks a ₹2.5L flat clawback with 100% forfeiture of accrued variable bonus.",
        ],
        "conflict_matrix": [
            {
                "issue": "Notice Period",
                "left_label": "Offer_Letter.txt §3",
                "left_text": "30 days' notice or salary buyout",
                "right_label": "Employee_Handbook_v4.txt §6.3",
                "right_text": "90 days mandatory; buyout optional",
                "impact": "Handbook prevails (§4), tripling your exit lock-in.",
                "recommended_fix": "Make Offer Letter §3 override the Handbook on notice and buyout.",
            },
            {
                "issue": "Legal Entity",
                "left_label": "Offer_Letter.txt §1",
                "left_text": "NovaStack Labs Pvt. Ltd. (India)",
                "right_label": "NDA_and_IP_Agreement.txt §7",
                "right_text": "NovaStack Holdings Pte. Ltd. (Singapore SIAC)",
                "impact": "IP disputes push you into offshore Singapore arbitration.",
                "recommended_fix": "Align NDA entity and governing law to your Indian employer.",
            },
            {
                "issue": "Side Projects & OSS",
                "left_label": "Offer_Letter.txt",
                "left_text": "Silent on personal GitHub / OSS",
                "right_label": "NDA_and_IP_Agreement.txt §2–§3",
                "right_text": "Assigns off-hours work + 6-mo post-exit tail",
                "impact": "Unapproved OSS contributions become Company Work Product.",
                "recommended_fix": "Attach a Prior Inventions schedule and carve out personal OSS.",
            },
            {
                "issue": "Exit Penalties",
                "left_label": "Offer_Letter.txt §2",
                "left_text": "Lists ₹18L CTC with no clawback",
                "right_label": "Handbook §6.5, §7.2 & NDA §8",
                "right_text": "₹2.5L clawback + bonus forfeit + ₹10L damages",
                "impact": "Leaving before 18 months exposes up to ₹5.5L in earned pay.",
                "recommended_fix": "Make training clawback pro-rata and cap/remove liquidated damages.",
            },
        ],
        "legal_sanity_notes": [
            "Verify with counsel: Post-termination 24-month non-competes face strict enforceability limits under Indian Contract Act §27.",
            "Verify with counsel: Unilateral 7-day email amendments (§11.4) should not alter signed notice, pay, or clawback terms.",
        ],
    }


def _populate_rental_demo(state: BlackboardState) -> None:
    state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="strategy", category="plan",
        title="Residential lease vs house rules reconciliation plan",
        content="Compare core commercial terms (deposit, lock-in, notice, escalation, landlord entry, deductions) between Leave_and_License_Agreement.txt and House_Rules_Addendum.txt.",
        severity="info", confidence=0.98, created_by=_m("seed_planner", "Planner", 0),
    ))
    s1 = state.add_signal("Do security deposit, lock-in, and rent escalation match across both documents?", "high")
    s2 = state.add_signal("Can the landlord enter without advance notice?", "high")
    s3 = state.add_signal("What automatic non-refundable deductions are hidden in the addendum?", "high")
    state.snapshot(0, "Iter 0 — Plan", "seed_planner generated strategy + 3 verification signals.")

    e_dep1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="deposit",
        title="Refundable deposit: INR 1.75L (5 months)",
        content="Main agreement sets a fully refundable INR 1,75,000 deposit returned in 15 days minus documented damage.",
        severity="info", source=SourceRef(document="Leave_and_License_Agreement.txt", section="§3 Security Deposit", evidence="refundable interest-free security deposit of INR 1,75,000 (5 months' rent)"),
        confidence=0.97, addresses_signals=[s1.id], created_by=_m("extractor_lease", "Doc Extractor", 1),
    ))
    e_lock1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="notice_period",
        title="6-month lock-in, 1-month notice, 5% escalation",
        content="Main lease allows exit after 6 months with 1 month's notice; annual renewal hike is 5%.",
        severity="info", source=SourceRef(document="Leave_and_License_Agreement.txt", section="§1 & §2", evidence="lock-in period is 6 months... 1 month's written notice... increase by 5% annually."),
        confidence=0.96, addresses_signals=[s1.id], created_by=_m("extractor_lease", "Doc Extractor", 1),
    ))
    e_ent1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="privacy",
        title="24-hour written notice required before entry",
        content="Landlord may enter only after 24h written notice between 10 AM and 6 PM.",
        severity="info", source=SourceRef(document="Leave_and_License_Agreement.txt", section="§4 Landlord Entry", evidence="only after providing at least 24 hours' prior written notice"),
        confidence=0.97, addresses_signals=[s2.id], created_by=_m("extractor_lease", "Doc Extractor", 1),
    ))
    e_dep2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="deposit",
        title="Addendum inflates deposit to INR 2.8L + INR 35k fee",
        content="Addendum demands INR 2,80,000 (8 months) with INR 35,000 non-refundable onboarding fee plus mandatory INR 45,000 painting deduction.",
        severity="critical", source=SourceRef(document="House_Rules_Addendum.txt", section="Clause 2 & 8", evidence="Total deposit held shall be INR 2,80,000... INR 35,000 is non-refundable... automatically deduct INR 45,000"),
        confidence=0.96, addresses_signals=[s1.id, s3.id], created_by=_m("extractor_rules", "Doc Extractor", 1),
    ))
    e_lock2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="notice_period",
        title="11-month lock-in, 60-day notice, 10% escalation",
        content="Addendum locks tenant in for full 11 months (forfeiting INR 70,000 on early exit), 60-day notice, and 10% hike.",
        severity="critical", source=SourceRef(document="House_Rules_Addendum.txt", section="Clause 4 & 6", evidence="minimum 11-month stay... forfeits 2 full months' rent (INR 70,000)... increases automatically by 10%"),
        confidence=0.96, addresses_signals=[s1.id], created_by=_m("extractor_rules", "Doc Extractor", 1),
    ))
    e_ent2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="privacy",
        title="Spare master key — entry with ZERO notice",
        content="Owner/caretaker can enter anytime 7 AM – 10 PM without prior notice using a spare master key.",
        severity="critical", source=SourceRef(document="House_Rules_Addendum.txt", section="Clause 10", evidence="retains a spare master key and may enter the apartment at any time between 7 AM and 10 PM without prior notice"),
        confidence=0.98, addresses_signals=[s2.id], created_by=_m("extractor_rules", "Doc Extractor", 1),
    ))
    state.snapshot(1, "Iter 1 — Extract", "2 parallel workers logged 6 grounded entries with exact clauses.")

    c1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="analysis", category="contradiction",
        title="TRIPLE CONTRADICTION: Deposit, Lock-in & Escalation all harsher in Addendum",
        content="Addendum jumps deposit from ₹1.75L→₹2.80L (+₹1.05L), lock-in from 6→11 months (+₹70k penalty), notice from 30→60 days, and escalation from 5%→10%.",
        severity="critical",
        source=SourceRef(document="Leave_and_License_Agreement.txt ↔ House_Rules_Addendum.txt", section="§1–§3 vs Clauses 2, 4, 6", evidence="₹1,75,000 / 6 mo / 5%  ≠  ₹2,80,000 / 11 mo / 10%"),
        confidence=0.99, supports=[e_dep1.id, e_dep2.id, e_lock1.id, e_lock2.id], addresses_signals=[s1.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.apply_contradiction_decay([e_dep1.id, e_lock1.id], factor=0.65, linked_id=c1.id)
    state.resolve_signal(s1.id, c1.id)

    c2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="analysis", category="contradiction",
        title="CONTRADICTION: 24h written notice vs no-notice master key entry",
        content="Main agreement guarantees 24h advance notice (10 AM–6 PM). Addendum Clause 10 completely strips that privacy right (7 AM–10 PM, no notice).",
        severity="critical",
        source=SourceRef(document="Leave_and_License_Agreement.txt ↔ House_Rules_Addendum.txt", section="§4 vs Clause 10", evidence="at least 24 hours' prior written notice  ≠  without prior notice"),
        confidence=0.99, supports=[e_ent1.id, e_ent2.id], addresses_signals=[s2.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.apply_contradiction_decay([e_ent1.id], factor=0.60, linked_id=c2.id)
    state.resolve_signal(s2.id, c2.id)

    c3 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="calculation", category="trap",
        title="INR 80,000 guaranteed non-refundable loss on move-out",
        content="Non-refundable ₹35,000 onboarding fee + unconditional ₹45,000 painting deduction means losing ₹80,000 even if you return the flat spotless.",
        severity="high",
        source=SourceRef(document="House_Rules_Addendum.txt", section="Clauses 2 & 8", evidence="INR 35,000 non-refundable + INR 45,000 automatic repainting"),
        confidence=0.97, supports=[e_dep2.id], addresses_signals=[s3.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.resolve_signal(s3.id, c3.id)
    state.snapshot(2, "Iter 2 — Verify", "cross_doc_verifier flagged 2 major contradiction sets + ₹80k guaranteed deduction trap.")

    state.metrics = [
        CallMetric(stage="iter0_seed_planner", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=340, completion_tokens=160, total_tokens=500, latency_ms=710, est_cost_usd=0.000502),
        CallMetric(stage="iter1_extract_lease", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=430, completion_tokens=220, total_tokens=650, latency_ms=920, est_cost_usd=0.000679),
        CallMetric(stage="iter1_extract_rules", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=460, completion_tokens=250, total_tokens=710, latency_ms=980, est_cost_usd=0.000763),
        CallMetric(stage="iter2_cross_doc_verifier", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=640, completion_tokens=330, total_tokens=970, latency_ms=1350, est_cost_usd=0.001017),
    ]
    state.executive_brief = {
        "verdict": "Do Not Sign As Written",
        "verdict_tone": "critical",
        "headline": "The House Rules Addendum quietly adds ₹1.05L in deposit, ₹80k in guaranteed deductions, and no-notice master-key entry.",
        "transaction_check": "Both files cover Flat 402, Greenview Residency — directly conflicting on deposit, lock-in, escalation, and entry privacy.",
        "tldr": [
            "Deposit jumps from ₹1.75L (refundable) to ₹2.80L, with ₹35k non-refundable plus ₹45k mandatory painting fee.",
            "Lock-in lengthens from 6 to 11 months, adding a ₹70k penalty and 60-day exit notice.",
            "Addendum Clause 10 strips your 24-hour notice guarantee by allowing unannounced entry with a master key.",
        ],
        "conflict_matrix": [
            {"issue": "Security Deposit", "left_label": "Agreement §3", "left_text": "₹1.75L fully refundable in 15 days", "right_label": "Addendum Clause 2 & 8", "right_text": "₹2.80L + ₹35k non-refundable + ₹45k paint", "impact": "Guaranteed ₹80k loss even if flat is spotless.", "recommended_fix": "Strike fixed deductions; limit to documented wear beyond normal use."},
            {"issue": "Lock-in & Hike", "left_label": "Agreement §1–§2", "left_text": "6-mo lock-in, 30d notice, 5% hike", "right_label": "Addendum Clause 4 & 6", "right_text": "11-mo lock-in, 60d notice, 10% hike", "impact": "Relocating early triggers ₹70k rent forfeiture.", "recommended_fix": "Keep main lease terms; delete duplicate addendum clauses."},
            {"issue": "Landlord Entry", "left_label": "Agreement §4", "left_text": "24h written notice, 10 AM–6 PM", "right_label": "Addendum Clause 10", "right_text": "Spare key, zero notice, 7 AM–10 PM", "impact": "Severe privacy loss for the tenant.", "recommended_fix": "Delete Clause 10 except for documented emergencies."},
        ],
        "legal_sanity_notes": [
            "Verify with counsel: Under state tenancy laws, excessive late penalties (₹1,000/day compounded) and unannounced entry may be unenforceable.",
        ],
    }


def _populate_saas_demo(state: BlackboardState) -> None:
    state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="strategy", category="plan",
        title="Enterprise SaaS compliance & AI data-rights audit",
        content="Reconcile data ownership, AI training license, deletion commitments, breach notification SLA, liability caps, and governing law across ToS, Privacy Policy, and DPA.",
        severity="info", confidence=0.98, created_by=_m("seed_planner", "Planner", 0),
    ))
    s1 = state.add_signal("Can CloudPulse train AI models on paid Customer Content?", "high")
    s2 = state.add_signal("Do breach notice timelines and deletion promises match across Privacy Policy and DPA?", "high")
    s3 = state.add_signal("Are liability caps and governing law consistent across the legal stack?", "high")
    state.snapshot(0, "Iter 0 — Plan", "seed_planner emitted 3 enterprise compliance signals.")

    e_own = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="ip",
        title="ToS promises 100% customer data ownership",
        content="Customer retains 100% ownership; CloudPulse claims no ownership rights.",
        severity="info", source=SourceRef(document="Terms_of_Service.txt", section="§3 Data Ownership", evidence="You retain 100% ownership of all prompts, files, datasets, and outputs"),
        confidence=0.95, addresses_signals=[s1.id], created_by=_m("extractor_tos", "Doc Extractor", 1),
    ))
    e_liab = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="liability",
        title="$100 vendor liability cap vs uncapped customer indemnity",
        content="Vendor caps total liability at lesser of $100 or 1 month's fee; customer indemnifies vendor with zero cap. Delaware governing law.",
        severity="critical", source=SourceRef(document="Terms_of_Service.txt", section="§8 & §11", evidence="shall not exceed the lesser of USD 100 or the fees paid... indemnify and hold CloudPulse harmless without cap"),
        confidence=0.98, addresses_signals=[s3.id], created_by=_m("extractor_tos", "Doc Extractor", 1),
    ))
    e_train = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="ai_training",
        title="Privacy Policy grants irrevocable AI model-training license",
        content="Perpetual, worldwide, irrevocable, sublicensable license to train internal & third-party AI models on paid workspace uploads; deletion does not remove trained weights.",
        severity="critical", source=SourceRef(document="Privacy_Policy.txt", section="§6 & §8", evidence="perpetual, worldwide, royalty-free, irrevocable, sublicensable license... to train, fine-tune, and benchmark internal and third-party AI models"),
        confidence=0.98, addresses_signals=[s1.id, s2.id], created_by=_m("extractor_privacy", "Doc Extractor", 1),
    ))
    e_law2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="jurisdiction",
        title="Privacy Policy mandates Singapore SIAC arbitration",
        content="Conflicts with Delaware courts specified in ToS §11.",
        severity="high", source=SourceRef(document="Privacy_Policy.txt", section="§10 Dispute Resolution", evidence="binding individual arbitration in Singapore under SIAC rules"),
        confidence=0.96, addresses_signals=[s3.id], created_by=_m("extractor_privacy", "Doc Extractor", 1),
    ))
    e_dpa = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="observation", category="compliance",
        title="DPA promises processor-only use, 72h breach notice, 30d deletion",
        content="DPA bans independent commercial reuse, requires 72h breach notification, and mandates full deletion within 30 days — yet defers liability to ToS $100 cap.",
        severity="high", source=SourceRef(document="Data_Processing_Addendum.txt", section="§2, §5, §7 & §9", evidence="no event later than 72 hours... delete all Personal Data within 30 days... Terms of Service limitation of liability (Section 8) caps all DPA-related claims"),
        confidence=0.97, addresses_signals=[s1.id, s2.id, s3.id], created_by=_m("extractor_dpa", "Doc Extractor", 1),
    ))
    state.snapshot(1, "Iter 1 — Extract", "3 parallel workers logged 5 grounded observations across ToS, Privacy Policy & DPA.")

    c1 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="analysis", category="contradiction",
        title="CONTRADICTION: Irrevocable AI training vs DPA processor-only rule",
        content="Privacy Policy §6 allows training third-party AI models on your paid workspace data and keeps it in weights forever. That directly conflicts with ToS §3's ownership framing and DPA §2's ban on independent commercial reuse.",
        severity="critical",
        source=SourceRef(document="Privacy_Policy.txt ↔ Data_Processing_Addendum.txt", section="§6 & §8 vs §2 & §7", evidence="irrevocable license to train third-party AI models  ≠  solely as a Data Processor; delete within 30 days"),
        confidence=0.99, supports=[e_own.id, e_train.id, e_dpa.id], addresses_signals=[s1.id, s2.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.apply_contradiction_decay([e_own.id], factor=0.62, linked_id=c1.id)
    state.resolve_signal(s1.id, c1.id)
    state.resolve_signal(s2.id, c1.id)

    c2 = state.add_entry(BlackboardEntry(
        id=state.next_entry_id(), type="analysis", category="contradiction",
        title="JURISDICTION CONFLICT & $100 DPA CAP: Delaware vs Singapore",
        content="ToS chooses Delaware courts while Privacy Policy forces Singapore SIAC arbitration. Worse, DPA §9 forces all GDPR/breach claims under ToS §8's $100 liability cap while you carry uncapped indemnity.",
        severity="critical",
        source=SourceRef(document="Terms_of_Service.txt ↔ Privacy_Policy.txt", section="§8, §11 vs §10 & DPA §9", evidence="Delaware courts, $100 cap  ≠  Singapore SIAC arbitration"),
        confidence=0.98, supports=[e_liab.id, e_law2.id, e_dpa.id], addresses_signals=[s3.id],
        created_by=_m("cross_doc_verifier", "Contradiction Judge", 2),
    ))
    state.apply_contradiction_decay([e_liab.id], factor=0.78, linked_id=c2.id)
    state.resolve_signal(s3.id, c2.id)
    state.snapshot(2, "Iter 2 — Verify", "cross_doc_verifier caught AI-training vs DPA conflict, jurisdiction mismatch, and $100 breach liability cap.")

    state.metrics = [
        CallMetric(stage="iter0_seed_planner", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=360, completion_tokens=165, total_tokens=525, latency_ms=730, est_cost_usd=0.000521),
        CallMetric(stage="iter1_extract_tos", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=420, completion_tokens=210, total_tokens=630, latency_ms=890, est_cost_usd=0.000651),
        CallMetric(stage="iter1_extract_privacy", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=440, completion_tokens=225, total_tokens=665, latency_ms=940, est_cost_usd=0.000695),
        CallMetric(stage="iter1_extract_dpa", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=400, completion_tokens=200, total_tokens=600, latency_ms=860, est_cost_usd=0.00062),
        CallMetric(stage="iter2_cross_doc_verifier", provider="demo_trace", model="gemini-3.5-flash-lite (sample trace)", prompt_tokens=720, completion_tokens=340, total_tokens=1060, latency_ms=1420, est_cost_usd=0.001066),
    ]
    state.executive_brief = {
        "verdict": "Do Not Sign As Written",
        "verdict_tone": "critical",
        "headline": "Privacy Policy §6 grants an irrevocable license to train third-party AI models on your paid data — capped by a $100 vendor liability limit.",
        "transaction_check": "All three files govern CloudPulse AI accounts, with direct conflicts on AI training rights, jurisdiction, and DPA liability.",
        "tldr": [
            "ToS says you own 100% of data, yet Privacy Policy §6 grants irrevocable AI training rights even on paid plans.",
            "Deletion removes UI access only — data stays in trained model weights and backups indefinitely.",
            "DPA defers all breach/GDPR liability back to the ToS $100 cap while your indemnity is uncapped.",
        ],
        "conflict_matrix": [
            {"issue": "AI Model Training", "left_label": "ToS §3 / DPA §2", "left_text": "100% ownership; processor-only use", "right_label": "Privacy Policy §6", "right_text": "Irrevocable license for internal & 3rd-party AI", "impact": "Confidential customer data can train external models.", "recommended_fix": "Opt out of training in writing across all paid workspaces."},
            {"issue": "Data Deletion", "left_label": "DPA §7", "left_text": "Permanent deletion within 30 days", "right_label": "Privacy Policy §8", "right_text": "Retained indefinitely in weights & backups", "impact": "Makes GDPR deletion certification impossible to fulfill.", "recommended_fix": "Require exclusion from training sets + written deletion certificate."},
            {"issue": "Forum & Liability", "left_label": "ToS §8 & §11", "left_text": "Delaware courts; $100 vendor cap", "right_label": "Privacy §10 / DPA §9", "right_text": "Singapore SIAC; DPA capped at $100", "impact": "Severe data breaches yield minimal recovery; split forums.", "recommended_fix": "Unify jurisdiction and raise breach cap to 12–24 months' fees."},
        ],
        "legal_sanity_notes": [
            "Verify with counsel: Allowing third-party model training on controller personal data conflicts with GDPR Art. 28 processor limits.",
        ],
    }
