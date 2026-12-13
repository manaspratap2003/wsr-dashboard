"""Authoritative Weekly Status Report (WSR) data definitions and structures for MediaBox and DragonFly."""
from datetime import datetime, timezone

WSR_EXECUTIVE_SUMMARY = {
    "program_name": "5FLOW TRANSFORMATION PROGRAM",
    "report_title": "Weekly Status Report",
    "report_date": "20 Nov 2026",
    "reporting_period": "14th Nov – 19th Nov 2026",
    "program_phase": "DELIVERY",
    "overall_status": "ON TRACK",
    "leadership_attention": [
        {
            "stream": "MediaBox",
            "topic": "Review SC resolution quality",
            "detail": "Biweekly meeting set with Estela to audit resolution standards and response SLAs."
        },
        {
            "stream": "DragonFly",
            "topic": "Infra team capacity & ownership",
            "detail": "Awaiting contact details. Jordan noted Infra has no capacity; enablement plan required."
        }
    ],
    "major_progress": [
        {
            "stream": "MediaBox",
            "text": "Q4 PI item delivery (2 Done, 5 In Progress) across 11 Dev / 8 BA items. NPP migration and L'Oreal infrastructure setup in progress."
        },
        {
            "stream": "DragonFly",
            "text": "Q4 PI item delivery in progress (1 Done, 3 In Progress) across 5 Dev / 5 BA / 2 On Hold. QC Assist Artwork to Source development complete; QA in progress."
        }
    ],
    "staffing_summary": {
        "onboarded": 37,
        "note": "Team fully staffed across engineering and solution consulting. No attrition reported this period.",
        "breakdown": [
            {"workstream": "MediaBox", "count": 10},
            {"workstream": "DragonFly", "count": 6},
            {"workstream": "Program & Governance", "count": 3},
            {"workstream": "AI / ML / Data", "count": 1}
        ]
    }
}

MEDIABOX_WSR = {
    "id": "mb",
    "name": "MediaBox",
    "short": "MB",
    "organization": "sgsco-cft",
    "project": "Mediabox",
    "url": "https://dev.azure.com/sgsco-cft/Mediabox",
    "owner": "Gaurav",
    "lead_sc": "Estela / Winter SC Team",
    "period": "12th Nov – 19th Nov 2026",
    "phase": "DELIVERY",
    "status": "ON TRACK",
    "health": "On track",
    "trend": "Improving",
    "strategic_update": [
        "Active involvement in Q4 PI item delivery (2 – Done, 5 - In Progress) (Total – 11-Dev, 8- PBA).",
        "34 Mandators ownership across 30+ Clients handed over to Winter SC team.",
        "New Implementations underway: Rockline (Dec 4 – ETA) and Dior (Dec 4 - ETA)."
    ],
    "highlights": {
        "engineering": [
            "Migration of existing NPP files to Azure Blob Storage is in progress, targeted for 23 November, with overall NPP migration tentatively planned for 13 December.",
            "L'Oreal Phase-1 infrastructure for Preprod has been provisioned. Deployment planning for Indep4 (Preprod) to use Azure PostgreSQL is scheduled for next week, pending confirmation from Jordan/Ibtissam (ETA 24-Dec).",
            "Development of the QC Assist Artwork-to-Source feature is complete for all 11 user stories, advancing to QA by 20 November."
        ],
        "solution_consulting": [
            "Nestle Purina: Saturn (3 lifecycles + workflows) PROD implementation completed.",
            "Rockline: Approval Workflow changes - CSM review received and changes completed in UAT. Customer Feedback pending from Nov 13.",
            "Dior: Supplier Visibility - CSM feedback incorporated into UAT. Customer feedback pending from Nov 17.",
            "Louis Vuitton: Flashback button deployed across all lifecycles in PROD.",
            "Sisley: User Guide and Workflow diagrams delivered, feedback received."
        ]
    },
    "blockers_risks": [
        {"title": "Paris Team Handover", "detail": "Handover completion targeted for first week of December; tracking inflight vs planned work items with Jordan."},
        {"title": "Q4 PI Delivery Risk", "detail": "Completion of QC Assist Artwork Revision and Support Enhancements is at risk due to additional security items and L'Oreal performance investigation."},
        {"title": "SC Resolution Quality Review", "detail": "Plan of action in progress with Estela to standardize ticket resolution speed and interaction quality."},
        {"title": "Rockline Customer Feedback", "detail": "UAT feedback pending from customer since Nov 13; follow-up escalated via CSM."}
    ],
    "next_week_focus": [
        "Continue development on assigned enhancement and customer tickets (NPP, Energizer, Altria, TGT, Starpack, LVMH, Dior).",
        "Progress core implementations: Rockline, Dior and NPP migration.",
        "Conduct user training for Altria and publish documentation updates for Sisley.",
        "Activate Monali's PTO coverage across Froneri, GB Foods, Lactalis, Aqua di Parma, IBERCONSA, Cartier, and Carambar."
    ],
    "delivery_metrics": {
        "cycle_time_days": 28,
        "cycle_time_label": "Started to Completed · 30-day window",
        "cycle_bugs": 48,
        "cycle_other": 28,
        "average_velocity": 71,
        "velocity_iterations": [
            {"sprint": "Sprint 11", "planned": 20, "completed": 27, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 12", "planned": 30, "completed": 40, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 13", "planned": 40, "completed": 50, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 14", "planned": 45, "completed": 58, "late": 5, "incomplete": 0},
            {"sprint": "Sprint 15", "planned": 40, "completed": 48, "late": 2, "incomplete": 0},
            {"sprint": "Sprint 16", "planned": 65, "completed": 71, "late": 0, "incomplete": 6, "current": True}
        ],
        "customer_tickets": {
            "total_worked_on": 43,
            "closed": 12,
            "new_this_week": 9,
            "breakdown": [
                {"name": "Pending", "count": 23, "color": "#F97316"},
                {"name": "Bug fix required", "count": 14, "color": "#EA580C"},
                {"name": "Stakeholder response", "count": 9, "color": "#FBBF24"},
                {"name": "Active", "count": 8, "color": "#3B82F6"},
                {"name": "Closed", "count": 12, "color": "#10B981"}
            ]
        },
        "bugs_issues": {
            "sprint": "Sprint 15",
            "issues": 14,
            "bugs": 27
        },
        "regression_suite": {
            "total_hours": 17,
            "items": [
                {"name": "TAG workflows (48 workflows)", "hours": 12},
                {"name": "Modular regression (65 scripts)", "hours": 3},
                {"name": "NPP specific scripts", "hours": 1},
                {"name": "Sephora smoke test", "hours": 1}
            ]
        }
    },
    "sc_metrics": {
        "reporting_window": "11 Nov – 17 Nov 2026",
        "resources": "MB: total resource count - L3 - Current Team (5) · New Additions (3)",
        "total_tickets": 335,
        "closed": 306,
        "await_info": 20,
        "await_change": 5,
        "open": 4,
        "l1_l2": 318,
        "current_l3": 2,
        "new_additions_l3": 12,
        "top_categories": [
            {"name": "Account Permissions", "count": 79},
            {"name": "Account Creation", "count": 73},
            {"name": "Password Reset", "count": 58},
            {"name": "Greenlight Viewer", "count": 18},
            {"name": "Account Unlock", "count": 17}
        ],
        "top_clients": [
            {"name": "Tag", "count": 120},
            {"name": "Prompt", "count": 44},
            {"name": "Kroger", "count": 26},
            {"name": "Starpack", "count": 24},
            {"name": "Froneri", "count": 18}
        ],
        "daily_closures": [
            {"date": "11 Nov", "count": 51},
            {"date": "12 Nov", "count": 48},
            {"date": "13 Nov", "count": 40},
            {"date": "16 Nov", "count": 75},
            {"date": "17 Nov", "count": 74}
        ],
        "quality_metrics": {
            "ftr_resolution": 100,
            "multi_interaction_rate": 0,
            "acknowledged_24h": 100
        }
    },
    "delivery_plan": [
        {"num": 1, "work_item": "Performance Enhancements", "priority": "P0", "type": "Committed", "owner": "Remya", "status": "InProgress", "dependencies": "FEATURE 18669, FEATURE 40293"},
        {"num": 2, "work_item": "Security / Vulnerability Fixes", "priority": "P0", "type": "Committed", "owner": "Sundar", "status": "Complete", "dependencies": "Pen-test tickets from Nov not in this PI"},
        {"num": 3, "work_item": "QC Assist Artwork to Source", "priority": "P0", "type": "Committed", "owner": "Sudarshan / Bhaskar", "status": "InProgress", "dependencies": "11 user stories, move to QA by 20 Nov"},
        {"num": 4, "work_item": "QC Assist Mapping of Languages", "priority": "P0", "type": "Committed", "owner": "N/A", "status": "Complete", "dependencies": "Language mapping verified across locales"},
        {"num": 5, "work_item": "L'Oreal Infrastructure Upgrade (XL)", "priority": "P0", "type": "Conditional", "owner": "Bhaskar", "status": "InProgress", "dependencies": "Preprod provisioned, Indep4 ETA 24-Dec"},
        {"num": 6, "work_item": "Decommission old hardware (Dialog, Archibald)", "priority": "P0", "type": "Conditional", "owner": "Ajinkiya", "status": "InProgress", "dependencies": "Only NPP migration"},
        {"num": 7, "work_item": "QC Assist Feedback Rating", "priority": "P1", "type": "OnHold", "owner": "Sudarshan", "status": "Not started", "dependencies": "Tickets to be refined before sprint"},
        {"num": 8, "work_item": "Client requests", "priority": "P1", "type": "TBD", "owner": "Dev", "status": "TBD", "dependencies": "Logic app request"},
        {"num": 9, "work_item": "QC Assist Artwork Revision (Discovery)", "priority": "P1", "type": "Committed", "owner": "PBA", "status": "TBD", "dependencies": "Architecture scoping"},
        {"num": 10, "work_item": "QC Assist Artwork Revision (Development)", "priority": "P1", "type": "Stretch", "owner": "DEV", "status": "TBD", "dependencies": "Pending discovery signoff"},
        {"num": 11, "work_item": "Evaluate AI Credit Wallet (Discovery)", "priority": "P1", "type": "Conditional", "owner": "PBA", "status": "TBD", "dependencies": "Credit consumption model"},
        {"num": 12, "work_item": "NeuralBrush Integration (Artwork Automation) — Discovery", "priority": "P1", "type": "Conditional", "owner": "PBA", "status": "TBD", "dependencies": "Workflow automation review"},
        {"num": 13, "work_item": "Integrating AI Briefing (Discovery)", "priority": "P2", "type": "Committed", "owner": "PBA", "status": "TBD", "dependencies": "Briefing intake specs"},
        {"num": 14, "work_item": "Integrating Data Extractor (Discovery)", "priority": "P2", "type": "Committed", "owner": "PBA", "status": "TBD", "dependencies": "Data pipeline schema"},
        {"num": 15, "work_item": "Support Enhancements (incl. Automatic Account Creation)", "priority": "P2", "type": "Conditional", "owner": "DEV", "status": "TBD", "dependencies": "Stories in drafting state (item 29768)"},
        {"num": 16, "work_item": "QC Assist – Custom Rulebook (Discovery)", "priority": "P2", "type": "Stretch", "owner": "PBA", "status": "TBD", "dependencies": "Rulebook parser"},
        {"num": 17, "work_item": "NeuralBrush Integration (InDesign) — Discovery", "priority": "P2", "type": "Stretch", "owner": "PBA", "status": "TBD", "dependencies": "InDesign server bridge"},
        {"num": 18, "work_item": "Indep7 Security issues", "priority": "P1", "type": "Committed", "owner": "Veera", "status": "InProgress", "dependencies": "FEATURE 37926"},
        {"num": 19, "work_item": "Loreal performance issue", "priority": "P1", "type": "Committed", "owner": "Ajinkiya", "status": "Not started", "dependencies": "USER STORY 44259 created"}
    ],
    "sample_work_items": {
        "updated": [
            {"id": "18669", "title": "Performance Enhancements: DB Query Optimization", "type": "Feature", "state": "Active", "priority": 1, "assigned_to": "Remya", "changed_at": "2026-11-19T14:32:00Z", "iteration": "Iteration 16"},
            {"id": "40293", "title": "MediaBox Cloud Storage Asset Indexing", "type": "Feature", "state": "Active", "priority": 1, "assigned_to": "Remya", "changed_at": "2026-11-19T11:15:00Z", "iteration": "Iteration 16"},
            {"id": "44101", "title": "QC Assist Artwork to Source: Comparison Endpoint", "type": "User Story", "state": "Resolved", "priority": 1, "assigned_to": "Sudarshan", "changed_at": "2026-11-18T16:45:00Z", "iteration": "Iteration 16"},
            {"id": "44102", "title": "QC Assist Language Mapping Config", "type": "User Story", "state": "Closed", "priority": 1, "assigned_to": "Bhaskar", "changed_at": "2026-11-17T09:20:00Z", "iteration": "Iteration 16"},
            {"id": "44150", "title": "NPP Blob Storage Migration Phase 1", "type": "Task", "state": "Active", "priority": 2, "assigned_to": "Bhaskar", "changed_at": "2026-11-18T18:10:00Z", "iteration": "Iteration 16"},
            {"id": "44180", "title": "L'Oreal Preprod PostgreSQL Provisioning", "type": "Task", "state": "Active", "priority": 2, "assigned_to": "Bhaskar", "changed_at": "2026-11-19T10:05:00Z", "iteration": "Iteration 16"},
            {"id": "44201", "title": "POPCO China user latency hotfix", "type": "Bug", "state": "Closed", "priority": 1, "assigned_to": "Veera", "changed_at": "2026-11-16T15:22:00Z", "iteration": "Iteration 16"},
            {"id": "44210", "title": "Saturn Nestlé Purina workflow validation in PROD", "type": "User Story", "state": "Closed", "priority": 2, "assigned_to": "Estela", "changed_at": "2026-11-15T13:40:00Z", "iteration": "Iteration 16"}
        ],
        "non_updated": [
            {"id": "37926", "title": "Indep7 Security Patch Validation", "type": "Feature", "state": "Active", "priority": 2, "assigned_to": "Veera", "changed_at": "2026-11-04T08:12:00Z", "iteration": "Iteration 15"},
            {"id": "44259", "title": "L'Oreal Asset Rendering Performance Spikes", "type": "User Story", "state": "New", "priority": 2, "assigned_to": "Ajinkiya", "changed_at": "2026-11-06T14:30:00Z", "iteration": "Iteration 16"},
            {"id": "43890", "title": "Logic App webhook integration for external briefs", "type": "Task", "state": "New", "priority": 3, "assigned_to": "Dev", "changed_at": "2026-10-28T11:00:00Z", "iteration": "Backlog"},
            {"id": "29768", "title": "Automatic Account Creation & Provisioning Engine", "type": "User Story", "state": "Proposed", "priority": 3, "assigned_to": "Unassigned", "changed_at": "2026-10-22T09:40:00Z", "iteration": "Backlog"},
            {"id": "31102", "title": "Decommission Dialog & Archibald legacy compute nodes", "type": "Task", "state": "Active", "priority": 2, "assigned_to": "Ajinkiya", "changed_at": "2026-11-02T16:20:00Z", "iteration": "Iteration 15"}
        ]
    },
    "pipelines": [
        {"name": "MediaBox-Core-CI", "status": "Succeeded", "duration": "14m 22s", "branch": "main", "last_run": "2026-11-19T21:40:00Z"},
        {"name": "MediaBox-TAG-Regression", "status": "Succeeded", "duration": "12h 05m", "branch": "release/3.6.3", "last_run": "2026-11-18T04:15:00Z"},
        {"name": "MediaBox-Modular-Regression", "status": "Succeeded", "duration": "3h 12m", "branch": "release/3.6.3", "last_run": "2026-11-19T02:00:00Z"},
        {"name": "NPP-Migration-Scripts-Validation", "status": "Succeeded", "duration": "58m 10s", "branch": "feat/npp-blob", "last_run": "2026-11-19T18:30:00Z"},
        {"name": "Sephora-Smoke-Test", "status": "Succeeded", "duration": "48m 12s", "branch": "main", "last_run": "2026-11-19T12:00:00Z"}
    ]
}

DRAGONFLY_WSR = {
    "id": "df",
    "name": "DragonFly",
    "short": "DF",
    "organization": "sgsintl",
    "project": "SGSCO.Dragonfly",
    "url": "https://dev.azure.com/sgsintl/SGSCO.Dragonfly",
    "owner": "Murugesan",
    "lead_qa": "Vijai / QA Team",
    "period": "12th Nov – 18th Nov 2026",
    "phase": "DELIVERY",
    "status": "ON TRACK",
    "health": "On track",
    "trend": "Improving",
    "strategic_update": [
        "Active involvement in Q4 PI item delivery – (1/3/12 completed/InProgress) (5 Dev, 5 PBA, 2 onHold).",
        "Automated Regression Test cases addition to pipeline completed in Sandbox environments.",
        "Ownership of 18 Mandators across 15+ Clients (Starbucks, Mondelez, Mission Foods, TWE, Morrisons, Best Buy, Allied Bakeries, Kerry Ingredients etc).",
        "Best Buy Implementation in PROD: Feb 1, 2027 (ETA)."
    ],
    "highlights": {
        "engineering": [
            "QC Assist in UAT: Artwork-to-Source Comparison successfully deployed to UAT; live demo presented to Rebecca and Jordan on Nov 16. Added validations to configure comparison fields before job submission.",
            "QC Assist in Dev: Retrieving Artwork Annotations JSON and attachments from Greenlight completed, deployed to Sandbox Nov 20.",
            "Customer Support Email in Dev: 1 user story completed and deployed in sandbox for testing; second story finishing by Nov 20.",
            "Flow AI: Architecture analysis completed and walkthrough delivered to Jordan; clarifications in progress with Flow AI core team.",
            "Regression Test Suite: Update of QC Assist test cases in progress."
        ],
        "solution_consulting": [
            "Mondelez: 2FA/MFA enablement successfully completed.",
            "Best Buy: New Workflow requirement grooming sessions completed (3 sessions held)."
        ]
    },
    "blockers_risks": [
        {"title": "DragonFly Infra Contact & Capacity", "detail": "Awaiting contact details. Jordan noted Infra team has no capacity; team currently lacks skillset to operate infra independently (Owner: Vijai/Jordan · Non-blocking)."},
        {"title": "Dr Dennis Gross Feedback", "detail": "Deployment completed in PROD; customer acceptance feedback pending since 11/11."}
    ],
    "next_week_focus": [
        "Deploy Sprint 23 deliverables to UAT and host stakeholder demo.",
        "Sprint 24 planning: groom next batch of QC Assist Artwork Revision stories.",
        "Continue resolving SC tickets for Mondelez, Morrisons, and global clients.",
        "Best Buy implementation: finish specification review and continue client workshops."
    ],
    "delivery_metrics": {
        "cycle_time_days": 47,
        "cycle_time_label": "Started to Completed · 30-day window",
        "cycle_tickets": 3,
        "average_velocity": 17,
        "velocity_iterations": [
            {"sprint": "Sprint 18", "planned": 15, "completed": 18, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 19", "planned": 12, "completed": 11, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 20", "planned": 25, "completed": 28, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 21", "planned": 20, "completed": 22, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 22", "planned": 10, "completed": 8, "late": 0, "incomplete": 0},
            {"sprint": "Sprint 23", "planned": 70, "completed": 17, "late": 0, "incomplete": 53, "current": True}
        ],
        "customer_tickets": {
            "total_worked_on": 3,
            "closed": 3,
            "new_this_week": 1,
            "pending": 0,
            "breakdown": [
                {"name": "Closed", "count": 3, "color": "#10B981"},
                {"name": "Pending", "count": 0, "color": "#F97316"}
            ]
        },
        "bugs_issues": {
            "sprint": "Sprint 22",
            "sandbox": 3,
            "uat": 0,
            "prod": 0
        },
        "release_validation_time": {
            "manual_qa": "5 days",
            "automated_pipeline": "50 min",
            "narrative": "50-minute automated pipeline run replaces 5 days of manual QA per release."
        }
    },
    "sc_metrics": {
        "reporting_window": "11 Nov – 17 Nov 2026",
        "resources": "DF: total resource count - L3 - Current Team (3) · New Additions (1)",
        "total_tickets": 74,
        "closed": 61,
        "await_info": 10,
        "await_change": 0,
        "open": 3,
        "l1_l2": 57,
        "current_l3": 12,
        "new_additions_l3": 5,
        "top_categories": [
            {"name": "New User Account", "count": 18},
            {"name": "User Access", "count": 11},
            {"name": "Master Data", "count": 11},
            {"name": "Update User Account", "count": 6},
            {"name": "Request for Information", "count": 6}
        ],
        "top_clients": [
            {"name": "Mondelez", "count": 13},
            {"name": "Morrisons", "count": 12},
            {"name": "Kellanova", "count": 9},
            {"name": "Grupo Bimbo", "count": 6},
            {"name": "Orkla", "count": 5}
        ],
        "daily_closures": [
            {"date": "11 Nov", "count": 14},
            {"date": "12 Nov", "count": 9},
            {"date": "13 Nov", "count": 7},
            {"date": "16 Nov", "count": 15},
            {"date": "17 Nov", "count": 10}
        ],
        "quality_metrics": {
            "ftr_resolution": 100,
            "multi_interaction_rate": 0,
            "acknowledged_24h": 100
        }
    },
    "delivery_plan": [
        {"num": 1, "feature": "QC Assist Artwork to Source", "priority": "P0", "type": "Committed", "status": "Completed", "qa_ownership": "Dev", "due_sprint": "Sprint 22", "dependencies": "Feature 291869"},
        {"num": 2, "feature": "Complete Security Items (OWASP, jQuery)", "priority": "P0", "type": "Committed", "status": "InProgress", "qa_ownership": "Dev", "due_sprint": "Sprint 26", "dependencies": "jQuery updates after 15 Dec; 4-week UAT staging"},
        {"num": 3, "feature": "Support Enhancements", "priority": "P0", "type": "Committed", "status": "InProgress", "qa_ownership": "Dev", "due_sprint": "Sprint 24", "dependencies": "ServiceNow integration and custom email support"},
        {"num": 4, "feature": "QC Assist Artwork Revision", "priority": "P1", "type": "Conditional", "status": "InProgress", "qa_ownership": "Dev", "due_sprint": "Sprint 25", "dependencies": "Stories to be refined; QC Assist changes"},
        {"num": 5, "feature": "QC Assist Feedback Rating", "priority": "P1", "type": "Conditional", "status": "OnHold", "qa_ownership": "TBD", "due_sprint": "TBD", "dependencies": "Stories not created"},
        {"num": 6, "feature": "AI Analysis & Reporting", "priority": "P1", "type": "Conditional", "status": "Planned", "qa_ownership": "TBD", "due_sprint": "Sprint 26", "dependencies": "Stories not created"},
        {"num": 7, "feature": "Evaluate AI Credit Wallet (Discovery)", "priority": "P1", "type": "Conditional", "status": "TBD", "qa_ownership": "BA", "due_sprint": "TBD", "dependencies": "Architecture scoping"},
        {"num": 8, "feature": "Explore Integrating AI Briefing (Discovery)", "priority": "P2", "type": "Committed", "status": "TBD", "qa_ownership": "BA", "due_sprint": "TBD", "dependencies": "Intake workflow review"},
        {"num": 9, "feature": "Integrating Data Extractor (Discovery)", "priority": "P2", "type": "Committed", "status": "TBD", "qa_ownership": "BA", "due_sprint": "TBD", "dependencies": "Data pipeline validation"},
        {"num": 10, "feature": "Integrate Copy Management (POC)", "priority": "P2", "type": "Conditional", "status": "TBD", "qa_ownership": "TBD", "due_sprint": "Q1 next year", "dependencies": "POC target early 2027"},
        {"num": 11, "feature": "QC Assist - Custom Rulebook (Discovery)", "priority": "P2", "type": "Stretch", "status": "TBD", "qa_ownership": "BA", "due_sprint": "TBD", "dependencies": "Rule engine definition"},
        {"num": 12, "feature": "QC Assist Metrics", "priority": "—", "type": "—", "status": "OnHold", "qa_ownership": "TBD", "due_sprint": "TBD", "dependencies": "Metrics pipeline"}
    ],
    "sample_work_items": {
        "updated": [
            {"id": "291869", "title": "QC Assist Artwork to Source Comparison Feature", "type": "Feature", "state": "Completed", "priority": 1, "assigned_to": "Murugesan", "changed_at": "2026-11-18T17:15:00Z", "iteration": "Sprint 22"},
            {"id": "292010", "title": "Retrieve Artwork Annotations JSON & Attachments from Greenlight", "type": "User Story", "state": "Resolved", "priority": 1, "assigned_to": "Vijai", "changed_at": "2026-11-19T16:40:00Z", "iteration": "Sprint 23"},
            {"id": "292040", "title": "Customer Support Email Webhook Handler in Sandbox", "type": "User Story", "state": "Active", "priority": 2, "assigned_to": "Murugesan", "changed_at": "2026-11-19T11:20:00Z", "iteration": "Sprint 23"},
            {"id": "291990", "title": "Mondelez 2FA / Multi-Factor Authentication Rollout", "type": "Task", "state": "Closed", "priority": 1, "assigned_to": "Vijai", "changed_at": "2026-11-17T14:50:00Z", "iteration": "Sprint 23"},
            {"id": "292080", "title": "QC Assist Field Comparison Validations Pre-Submission", "type": "Bug", "state": "Active", "priority": 1, "assigned_to": "Murugesan", "changed_at": "2026-11-18T10:10:00Z", "iteration": "Sprint 23"}
        ],
        "non_updated": [
            {"id": "291500", "title": "Security Remediation: jQuery version upgrade & OWASP top 10", "type": "Feature", "state": "Active", "priority": 1, "assigned_to": "Murugesan", "changed_at": "2026-11-03T10:15:00Z", "iteration": "Sprint 26"},
            {"id": "291620", "title": "Best Buy New Workflow Technical Architecture & Spec", "type": "User Story", "state": "Proposed", "priority": 2, "assigned_to": "Vijai", "changed_at": "2026-11-05T12:00:00Z", "iteration": "Backlog"},
            {"id": "291750", "title": "Flow AI Prompt Architecture & Client Bridge", "type": "Task", "state": "Active", "priority": 2, "assigned_to": "Murugesan", "changed_at": "2026-11-08T15:30:00Z", "iteration": "Sprint 23"},
            {"id": "291410", "title": "DragonFly Sandbox Automated Regression Pipeline Hook", "type": "Task", "state": "Active", "priority": 2, "assigned_to": "Vijai", "changed_at": "2026-11-07T09:45:00Z", "iteration": "Sprint 22"}
        ]
    },
    "pipelines": [
        {"name": "DragonFly-Automated-Release-Pipeline", "status": "Succeeded", "duration": "50m 14s", "branch": "main", "last_run": "2026-11-19T19:30:00Z"},
        {"name": "DragonFly-Sandbox-Regression", "status": "Succeeded", "duration": "42m 05s", "branch": "sandbox/sprint-23", "last_run": "2026-11-19T15:10:00Z"},
        {"name": "DragonFly-UAT-Deployment", "status": "Succeeded", "duration": "28m 40s", "branch": "release/sprint-22", "last_run": "2026-11-16T18:00:00Z"},
        {"name": "DragonFly-Security-OWASP-Scan", "status": "Succeeded", "duration": "35m 12s", "branch": "main", "last_run": "2026-11-18T23:00:00Z"}
    ]
}

PROJECT_WSR_MAP = {
    "mb": MEDIABOX_WSR,
    "df": DRAGONFLY_WSR
}
