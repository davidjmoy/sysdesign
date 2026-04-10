"""
Azure Well-Architected Review Engine
Based on the Azure Well-Architected Framework (WAF) pillars.
"""
import uuid
from datetime import datetime, timezone


PILLARS = {
    "reliability": {
        "name": "Reliability",
        "icon": "🛡️",
        "color": "#3b82f6",
        "description": "Ensure your workload meets its availability commitments.",
        "questions": [
            {
                "id": "rel-1",
                "text": "Have you defined availability targets (SLA/SLO/SLI) for your workload?",
                "guidance": "Define composite SLAs. Azure SLA calculator can help compute end-to-end targets.",
                "recommendation": "Use Azure SLA calculator and define SLOs for each tier.",
                "weight": 3,
            },
            {
                "id": "rel-2",
                "text": "Is your workload deployed across multiple Availability Zones?",
                "guidance": "Zone-redundant deployments protect against datacenter-level failures.",
                "recommendation": "Enable Availability Zones for App Service, AKS, SQL, and Storage.",
                "weight": 3,
            },
            {
                "id": "rel-3",
                "text": "Do you have a disaster recovery plan with defined RTO and RPO?",
                "guidance": "Document recovery procedures and validate with regular drills.",
                "recommendation": "Use Azure Site Recovery and geo-redundant storage (GRS).",
                "weight": 3,
            },
            {
                "id": "rel-4",
                "text": "Are health probes and liveness checks configured for all services?",
                "guidance": "Health endpoints should verify downstream dependency availability.",
                "recommendation": "Implement /health endpoints and configure Azure Load Balancer probes.",
                "weight": 2,
            },
            {
                "id": "rel-5",
                "text": "Do you implement retry policies with exponential backoff for transient failures?",
                "guidance": "Transient faults are common in cloud. Use Polly (.NET) or tenacity (Python).",
                "recommendation": "Add retry + circuit-breaker patterns using SDK retry policies.",
                "weight": 2,
            },
            {
                "id": "rel-6",
                "text": "Do you perform regular failure injection / chaos testing?",
                "guidance": "Azure Chaos Studio can simulate real-world outages safely.",
                "recommendation": "Run quarterly chaos experiments with Azure Chaos Studio.",
                "weight": 1,
            },
            {
                "id": "rel-7",
                "text": "Are your databases configured with automated backups and point-in-time restore?",
                "guidance": "Azure SQL and Cosmos DB provide built-in backup capabilities.",
                "recommendation": "Enable automated backups with geo-redundant backup storage.",
                "weight": 2,
            },
        ],
    },
    "security": {
        "name": "Security",
        "icon": "🔒",
        "color": "#ef4444",
        "description": "Protect your workload from threats and vulnerabilities.",
        "questions": [
            {
                "id": "sec-1",
                "text": "Is Azure Active Directory (Entra ID) used for all authentication?",
                "guidance": "Centralized identity with Azure AD enables MFA, Conditional Access, and SSO.",
                "recommendation": "Migrate all apps to Azure AD (Entra ID) authentication with MFA.",
                "weight": 3,
            },
            {
                "id": "sec-2",
                "text": "Are secrets and keys stored in Azure Key Vault (not in code or config)?",
                "guidance": "Never store secrets in source code, environment variables or app settings directly.",
                "recommendation": "Use Key Vault references in App Service, or Managed Identity + SDK access.",
                "weight": 3,
            },
            {
                "id": "sec-3",
                "text": "Is network traffic segmented using NSGs, Private Endpoints, or Azure Firewall?",
                "guidance": "Minimize attack surface by restricting network flows to only what is required.",
                "recommendation": "Deploy Private Endpoints for PaaS services and use NSGs with deny-by-default.",
                "weight": 3,
            },
            {
                "id": "sec-4",
                "text": "Is Microsoft Defender for Cloud enabled with Secure Score monitoring?",
                "guidance": "Defender for Cloud provides continuous security assessment and recommendations.",
                "recommendation": "Enable Defender for Cloud on all subscriptions, target Secure Score > 70%.",
                "weight": 2,
            },
            {
                "id": "sec-5",
                "text": "Are all data stores encrypted at rest and in transit?",
                "guidance": "Azure Storage, SQL, and Cosmos DB support encryption by default, but verify TLS enforcement.",
                "recommendation": "Enforce TLS 1.2+, enable CMK for sensitive data, and disable plain HTTP.",
                "weight": 2,
            },
            {
                "id": "sec-6",
                "text": "Do you follow the principle of least privilege for RBAC assignments?",
                "guidance": "Avoid Owner/Contributor at subscription scope. Use custom roles where needed.",
                "recommendation": "Audit RBAC with Azure AD Access Reviews and use PIM for elevated access.",
                "weight": 2,
            },
            {
                "id": "sec-7",
                "text": "Is there a vulnerability management process with regular patching?",
                "guidance": "Use Azure Update Manager for VMs and dependabot/trivy for container images.",
                "recommendation": "Enable Azure Update Manager and scan container images in CI/CD pipelines.",
                "weight": 2,
            },
        ],
    },
    "cost": {
        "name": "Cost Optimization",
        "icon": "💰",
        "color": "#22c55e",
        "description": "Manage and optimize costs without sacrificing capability.",
        "questions": [
            {
                "id": "cost-1",
                "text": "Do you use Azure Cost Management to track and forecast spending?",
                "guidance": "Budgets and alerts prevent surprise bills. Export data for detailed analysis.",
                "recommendation": "Set budgets per resource group with 80%/100% alert thresholds.",
                "weight": 3,
            },
            {
                "id": "cost-2",
                "text": "Are Reserved Instances or Savings Plans used for predictable workloads?",
                "guidance": "1-year or 3-year commitments can save 40-72% on compute costs.",
                "recommendation": "Analyze Azure Advisor reservation recommendations and purchase RIs.",
                "weight": 3,
            },
            {
                "id": "cost-3",
                "text": "Are non-production environments automatically shut down or scaled down?",
                "guidance": "Dev/test environments often run 24/7 unnecessarily, wasting budget.",
                "recommendation": "Use Azure Automation or Azure DevTest Labs for auto-shutdown schedules.",
                "weight": 2,
            },
            {
                "id": "cost-4",
                "text": "Do you right-size VMs and services based on actual usage metrics?",
                "guidance": "Azure Advisor identifies underutilized resources with resize recommendations.",
                "recommendation": "Review Azure Advisor cost recommendations monthly and right-size resources.",
                "weight": 2,
            },
            {
                "id": "cost-5",
                "text": "Are you using appropriate storage tiers (Hot/Cool/Archive)?",
                "guidance": "Lifecycle management policies can automatically tier blob data based on access patterns.",
                "recommendation": "Enable Blob lifecycle management to auto-tier infrequently accessed data.",
                "weight": 2,
            },
            {
                "id": "cost-6",
                "text": "Do you tag all resources with cost center / owner / environment?",
                "guidance": "Tags enable showback/chargeback and help identify orphaned resources.",
                "recommendation": "Enforce tagging via Azure Policy with required tags: CostCenter, Owner, Env.",
                "weight": 2,
            },
            {
                "id": "cost-7",
                "text": "Are you using Spot VMs or burstable SKUs where appropriate?",
                "guidance": "Spot VMs save up to 90% for interruptible workloads (batch, CI/CD).",
                "recommendation": "Use Spot VMs for batch jobs, B-series VMs for low-utilization workloads.",
                "weight": 1,
            },
        ],
    },
    "operations": {
        "name": "Operational Excellence",
        "icon": "⚙️",
        "color": "#a855f7",
        "description": "Run workloads effectively with modern DevOps practices.",
        "questions": [
            {
                "id": "ops-1",
                "text": "Is infrastructure defined as code (Bicep, Terraform, or ARM templates)?",
                "guidance": "IaC ensures repeatable, auditable, and version-controlled deployments.",
                "recommendation": "Adopt Bicep or Terraform for all Azure resources. Store in Git.",
                "weight": 3,
            },
            {
                "id": "ops-2",
                "text": "Do you have CI/CD pipelines for automated build, test, and deployment?",
                "guidance": "Azure DevOps Pipelines or GitHub Actions automate the deployment lifecycle.",
                "recommendation": "Implement Azure DevOps or GitHub Actions with staging slots and approval gates.",
                "weight": 3,
            },
            {
                "id": "ops-3",
                "text": "Is centralized logging and monitoring configured (Azure Monitor, Log Analytics)?",
                "guidance": "Correlate logs across services for faster root cause analysis.",
                "recommendation": "Deploy Azure Monitor Agent, send logs to Log Analytics, create workbooks.",
                "weight": 3,
            },
            {
                "id": "ops-4",
                "text": "Are alerts and dashboards defined for key performance indicators?",
                "guidance": "Proactive alerting reduces MTTR and prevents cascading failures.",
                "recommendation": "Create Azure Monitor alerts for CPU, memory, errors, and latency thresholds.",
                "weight": 2,
            },
            {
                "id": "ops-5",
                "text": "Do you have runbooks or automated remediation for common incidents?",
                "guidance": "Azure Automation runbooks can auto-remediate known issues.",
                "recommendation": "Create runbooks for top-5 recurring incidents and integrate with alerts.",
                "weight": 2,
            },
            {
                "id": "ops-6",
                "text": "Are deployments using blue-green, canary, or rolling update strategies?",
                "guidance": "Safe deployment practices reduce blast radius and enable quick rollback.",
                "recommendation": "Use App Service deployment slots or AKS rolling updates with health checks.",
                "weight": 2,
            },
            {
                "id": "ops-7",
                "text": "Is Application Insights enabled with distributed tracing?",
                "guidance": "End-to-end transaction tracing helps pinpoint performance bottlenecks.",
                "recommendation": "Enable Application Insights SDK and configure sampling for high-volume apps.",
                "weight": 1,
            },
        ],
    },
    "performance": {
        "name": "Performance Efficiency",
        "icon": "🚀",
        "color": "#f59e0b",
        "description": "Scale effectively and ensure responsive workload performance.",
        "questions": [
            {
                "id": "perf-1",
                "text": "Is autoscaling configured for compute resources (VMSS, App Service, AKS)?",
                "guidance": "Scale based on metrics (CPU, queue length, custom metrics) rather than schedules alone.",
                "recommendation": "Configure autoscale rules with scale-out/in thresholds and cooldown periods.",
                "weight": 3,
            },
            {
                "id": "perf-2",
                "text": "Are you using Azure CDN or Front Door for static content and global distribution?",
                "guidance": "CDN reduces latency for global users and offloads origin servers.",
                "recommendation": "Deploy Azure Front Door for global apps or Azure CDN for static assets.",
                "weight": 2,
            },
            {
                "id": "perf-3",
                "text": "Is Azure Cache for Redis used to reduce database load?",
                "guidance": "Caching session state, frequently accessed data, and query results improves response times.",
                "recommendation": "Implement Azure Cache for Redis with appropriate eviction and TTL policies.",
                "weight": 2,
            },
            {
                "id": "perf-4",
                "text": "Have you performed load testing to validate performance targets?",
                "guidance": "Azure Load Testing can simulate realistic traffic patterns against your workload.",
                "recommendation": "Run Azure Load Testing as part of CI/CD and before major releases.",
                "weight": 2,
            },
            {
                "id": "perf-5",
                "text": "Are database queries optimized with proper indexing and query analysis?",
                "guidance": "Use Azure SQL Query Performance Insight or Cosmos DB metrics to find slow queries.",
                "recommendation": "Enable Query Performance Insight, review index recommendations, fix N+1 patterns.",
                "weight": 2,
            },
            {
                "id": "perf-6",
                "text": "Are you using async messaging (Service Bus, Event Grid) to decouple components?",
                "guidance": "Async patterns prevent downstream slowness from cascading to the user.",
                "recommendation": "Use Azure Service Bus or Event Grid for inter-service communication.",
                "weight": 2,
            },
            {
                "id": "perf-7",
                "text": "Have you selected appropriate compute SKUs based on workload characteristics?",
                "guidance": "Compute-optimized, memory-optimized, and GPU SKUs serve different needs.",
                "recommendation": "Match VM families to workload profiles; use benchmark results to validate.",
                "weight": 1,
            },
        ],
    },
}


def get_pillars():
    """Return pillar metadata without questions."""
    return {
        pid: {
            "name": p["name"],
            "icon": p["icon"],
            "color": p["color"],
            "description": p["description"],
            "question_count": len(p["questions"]),
        }
        for pid, p in PILLARS.items()
    }


def get_questions(pillar_id):
    """Return questions for a given pillar."""
    pillar = PILLARS.get(pillar_id)
    if not pillar:
        return None
    return pillar["questions"]


# ---- In-memory review storage ----
_reviews = {}


def create_review(workload_name, description=""):
    review_id = uuid.uuid4().hex[:12]
    review = {
        "id": review_id,
        "workload_name": workload_name,
        "description": description,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "answers": {},  # {question_id: "yes"|"no"|"partial"|"na"}
        "notes": {},    # {question_id: "free text"}
    }
    _reviews[review_id] = review
    return review


def get_review(review_id):
    return _reviews.get(review_id)


def list_reviews():
    return [
        {"id": r["id"], "workload_name": r["workload_name"], "created_at": r["created_at"]}
        for r in _reviews.values()
    ]


def save_answer(review_id, question_id, answer, note=""):
    review = _reviews.get(review_id)
    if not review:
        return None
    if answer not in ("yes", "no", "partial", "na"):
        return None
    review["answers"][question_id] = answer
    if note:
        review["notes"][question_id] = note
    return review


SCORE_MAP = {"yes": 1.0, "partial": 0.5, "no": 0.0, "na": None}


def score_review(review_id):
    """Calculate per-pillar and overall scores."""
    review = _reviews.get(review_id)
    if not review:
        return None

    pillar_scores = {}
    all_recommendations = []

    for pid, pillar in PILLARS.items():
        total_weight = 0
        earned = 0
        applicable = 0
        recs = []

        for q in pillar["questions"]:
            ans = review["answers"].get(q["id"])
            score_val = SCORE_MAP.get(ans) if ans else None

            if score_val is None:
                continue  # unanswered or N/A

            applicable += 1
            total_weight += q["weight"]
            earned += score_val * q["weight"]

            if score_val < 1.0:
                recs.append({
                    "question_id": q["id"],
                    "question": q["text"],
                    "answer": ans,
                    "recommendation": q["recommendation"],
                    "priority": "high" if q["weight"] >= 3 else ("medium" if q["weight"] >= 2 else "low"),
                })

        pct = round((earned / total_weight) * 100) if total_weight > 0 else 0
        pillar_scores[pid] = {
            "name": pillar["name"],
            "icon": pillar["icon"],
            "color": pillar["color"],
            "score": pct,
            "answered": applicable,
            "total": len(pillar["questions"]),
            "recommendations": recs,
        }
        all_recommendations.extend(recs)

    overall = 0
    scored_pillars = [p for p in pillar_scores.values() if p["answered"] > 0]
    if scored_pillars:
        overall = round(sum(p["score"] for p in scored_pillars) / len(scored_pillars))

    # Sort recommendations: high → medium → low
    priority_order = {"high": 0, "medium": 1, "low": 2}
    all_recommendations.sort(key=lambda r: priority_order.get(r["priority"], 9))

    return {
        "review_id": review_id,
        "workload_name": review["workload_name"],
        "overall_score": overall,
        "pillar_scores": pillar_scores,
        "top_recommendations": all_recommendations[:10],
    }
