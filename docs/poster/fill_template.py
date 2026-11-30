"""Fill the course poster template's named text shapes with Rebound content.

Usage: unzip Project_Poster_Template.pptx into <unpacked-dir>, then python fill_template.py <unpacked-dir>,
then zip the folder back into a .pptx ([Content_Types].xml first).
Replaces the text of each named shape (first run keeps its formatting; extra runs in that paragraph are dropped).
"""
import re
import sys
from xml.sax.saxutils import escape

SLOT = {
    # header
    "project-title": "Rebound: deploy, back up, and verifiably recover apps on AWS",
    "project-subtitle": "A small platform that deploys a team's Node.js apps with their own PostgreSQL database, and proves every backup can be restored.",
    "team-authors": "Ahmad Marjeh  ·  Jason Keyrouz  ·  Abdulrahman Kaddoura  ·  Adam Al Khatib   ·   Fall 2026–27",
    # purpose & function
    "problem-prompt": "Small teams with a working app still have to set up hosting, a database, releases and backups, and rarely test a restore.",
    "function-prompt": "Sign in, deploy an app, get a URL and a private database, back up on demand or nightly, restore or undo a bad deploy in one click.",
    "outcome-prompt": "Each backup is tied to its app version; each restore is checked at a separate URL, and a nightly drill re-tests the newest backup.",
    "user-flow-prompt": "Deploy → back up → lose data → restore → verify",
    # design choices
    "design-row-1-left": "EKS, 2 managed nodes",
    "design-row-1-right": "Runs the API, the apps (scaled by HPA) and backup/restore Jobs. 2 × c7i-flex.large instead of Fargate: simpler controller setup, fixed hourly cost.",
    "design-row-2-left": "RDS + pg_dump in S3",
    "design-row-2-right": "One DB + login per app on a shared single-AZ instance. Dumps restore in seconds, checked by rows and content; later edits are lost.",
    "design-row-3-left": "CloudFront + one ALB",
    "design-row-3-right": "One HTTPS URL for dashboard, API and apps, routed by path. No custom domain, so CloudFront → ALB is HTTP inside AWS.",
    "design-row-4-left": "SQS + one worker",
    "design-row-4-right": "Backups, restores and deploys queue in SQS; one worker runs them in order and survives API restarts. Failures email the team (SNS).",
    "design-row-5-left": "Cognito, IRSA, KMS",
    "design-row-5-right": "Team sign-in, one IAM role per workload, no static keys, one KMS key for all data; CloudTrail and Budgets watch actions and spend.",
    "design-add-note": "All infrastructure is Terraform: a kept foundation stack and a per-session cluster stack.",
    # architecture
    "architecture-instructions": "One HTTPS entry point. Everything is created by Terraform; the cluster is destroyed after each session.",
    # the diagram itself is drawn by draw_diagram() below (the template's starter blocks are removed)
    "diagram-remove-note": "Kept between sessions: S3 backups, ECR images, Cognito users, SQS queue, CloudFront URL. Destroyed: VPC, EKS, RDS, ALB.",
    "architecture-checklist-heading": "Key flows",
    "architecture-checklist-1": "Request: browser → CloudFront → dashboard on S3, or /api and /apps → ALB → EKS pods",
    "architecture-checklist-2": "Release: GitHub Actions (OIDC) → test → build → ECR scan (no CRITICAL) → rolling update",
    "architecture-checklist-3": "Backup: API → SQS → worker → Job → pg_dump → S3 <app>/<time>-<imageTag>.dump (KMS)",
    "architecture-checklist-4": "Restore: Job → NEW database → same image at /apps/<app>-recovery → rows + content checked",
    "architecture-checklist-note": "One operation at a time; a repeated request never starts a job twice. Undo deploy rolls back code and data.",
    # cost
    "cost-estimate": "~ $33 / month",
    "cost-assumptions-prompt": "us-east-1 on-demand; cluster up 80 h/month, foundation always on",
    "cost-drivers-prompt": "EKS control plane and nodes (~70% of $0.38/h), then NAT and ALB. Left on 24/7: ~ $283/month.",
    # scalability
    "scale-load-prompt": "4 team members, notes-app plus copies deployed from the dashboard. Load test: 40 k6 users, 1,468 req/s, 0% errors.",
    "scale-design-prompt": "HPA at 60% CPU: 1 → 5 pods in 20 s (first in 8 s); p95 latency 5.6 ms → 46 ms; back to 1 pod ~2 min after the test.",
    "scale-limit-prompt": "Shared db.t4g.micro (~80 connections, 5 per pod) caps total pods; next step: PgBouncer or a larger instance.",
    # security
    "security-identity-prompt": "Cognito sign-in; one IAM role per workload (IRSA); CI via GitHub OIDC; DB passwords in Secrets Manager.",
    "security-network-prompt": "Only CloudFront and the ALB are public; EKS in private subnets; RDS in database subnets, open to EKS only.",
    "security-data-prompt": "One KMS key for S3, RDS, secrets and EKS Secrets; TLS-only, versioned backup bucket, 30-day retention.",
    "security-risk-prompt": "One app reading another's data: own DB and login per app, CONNECT revoked; an isolation Job proves the refusal.",
    "security-evidence": "Implemented: all of the above, plus CI blocks images with CRITICAL CVEs. Planned: verified RDS certificates, HTTPS to the ALB.",
    # footer
    "footer-print-note": "Source: github.com/adamk-codes/cmps297u-paas   ·   Live demo URL and QR code added after the final session",
}


def set_shape_text(xml: str, name: str, text: str) -> str:
    # The <p:sp> whose cNvPr name is exactly `name`.
    pattern = re.compile(r'<p:sp>(?:(?!</p:sp>).)*?<p:cNvPr id="\d+" name="' + re.escape(name) + r'".*?</p:sp>', re.S)
    m = pattern.search(xml)
    if not m:
        raise SystemExit(f"shape not found: {name}")
    sp = m.group(0)
    # Keep the first paragraph only, and in it the first run (with its formatting).
    body = re.search(r"<p:txBody>.*?</p:txBody>", sp, re.S).group(0)
    paras = re.findall(r"<a:p>.*?</a:p>|<a:p/>", body, re.S)
    first = next(p for p in paras if "<a:r>" in p)  # first paragraph that has text
    runs = re.findall(r"<a:r>.*?</a:r>", first, re.S)
    run = re.sub(r"<a:t>[^<]*</a:t>", "<a:t>" + escape(text) + "</a:t>", runs[0], count=1)
    if text != text.strip():
        run = run.replace("<a:t>", '<a:t xml:space="preserve">', 1)
    new_first = first.replace(runs[0], "\0RUN\0", 1)
    for r in runs[1:]:
        new_first = new_first.replace(r, "", 1)
    new_first = new_first.replace("\0RUN\0", run)
    new_body = body
    for p in paras:
        new_body = new_body.replace(p, "\0P\0" if p is first else "", 1)
    new_body = new_body.replace("\0P\0", new_first)
    return xml.replace(sp, sp.replace(body, new_body), 1)


IN = 914400  # EMU per inch
NAVY, TEAL, ORANGE, GREY_LINE, TEXT, MUTED = "1F2A44", "176B78", "FF9900", "B8C7D5", "14243A", "5F6F80"

# Template starter blocks replaced by the drawn diagram.
STARTER = ["aws-boundary", "aws-boundary-label"] + [
    f"diagram-{b}{s}" for b in ("client", "entry", "compute", "data") for s in ("", "-label", "-prompt")
] + [f"diagram-optional-{b}{s}" for b in ("identity", "observability", "other") for s in ("", "-label")]


def remove_shape(xml: str, name: str) -> str:
    pattern = re.compile(r'<p:sp>(?:(?!</p:sp>).)*?<p:cNvPr id="\d+" name="' + re.escape(name) + r'".*?</p:sp>', re.S)
    xml, n = pattern.subn("", xml, count=1)
    if not n:
        raise SystemExit(f"shape not found: {name}")
    return xml


class Drawing:
    def __init__(self, first_id: int):
        self.id, self.parts = first_id, []

    def _next(self) -> int:
        self.id += 1
        return self.id

    def rect(self, name, x, y, w, h, fill="FFFFFF", line=GREY_LINE, lw=1.5, dash=None, lines=(), anchor="ctr",
             align="ctr", radius=6000):
        """Rounded box at (x, y, w, h) inches. lines: [(text, pt, bold, colour)], one paragraph each."""
        ln = (f'<a:ln w="{int(lw * 12700)}"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill>'
              + (f'<a:prstDash val="{dash}"/>' if dash else "") + "</a:ln>") if line else "<a:ln><a:noFill/></a:ln>"
        paras = "".join(
            f'<a:p><a:pPr algn="{align}"/><a:r><a:rPr lang="en-US" sz="{int(pt * 100)}" b="{int(bold)}" dirty="0">'
            f'<a:solidFill><a:srgbClr val="{col}"/></a:solidFill><a:latin typeface="Arial"/><a:cs typeface="Arial"/>'
            f'</a:rPr><a:t>{escape(t)}</a:t></a:r></a:p>' for t, pt, bold, col in lines
        ) or '<a:p><a:endParaRPr lang="en-US"/></a:p>'
        ins = int(0.08 * IN)
        self.parts.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{self._next()}" name="dg-{name}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{int(x * IN)}" y="{int(y * IN)}"/><a:ext cx="{int(w * IN)}" cy="{int(h * IN)}"/></a:xfrm>'
            f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {radius}"/></a:avLst></a:prstGeom>'
            + (f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>") + ln +
            f'</p:spPr><p:txBody><a:bodyPr wrap="square" lIns="{ins}" tIns="{ins}" rIns="{ins}" bIns="{ins}" anchor="{anchor}">'
            f'<a:noAutofit/></a:bodyPr><a:lstStyle/>{paras}</p:txBody></p:sp>'
        )

    def node(self, name, x, y, w, h, title, role, line):
        self.rect(name, x, y, w, h, line=line, lw=2.25, lines=[(title, 18, True, TEXT)] + ([(role, 15, False, MUTED)] if role else []))

    def label(self, name, x, y, w, text, pt=15, col=MUTED, align="l"):
        self.rect(name, x, y, w, 0.4, fill=None, line=None, lines=[(text, pt, True, col)], align=align, anchor="t")

    def arrow(self, name, x1, y1, x2, y2):
        flip = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
        self.parts.append(
            f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{self._next()}" name="dg-{name}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
            f'<p:spPr><a:xfrm{flip}><a:off x="{int(min(x1, x2) * IN)}" y="{int(min(y1, y2) * IN)}"/>'
            f'<a:ext cx="{int(abs(x2 - x1) * IN)}" cy="{int(abs(y2 - y1) * IN)}"/></a:xfrm>'
            '<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
            f'<a:ln w="31750"><a:solidFill><a:srgbClr val="{NAVY}"/></a:solidFill>'
            '<a:tailEnd type="triangle" w="med" len="med"/></a:ln></p:spPr></p:cxnSp>'
        )


def draw_diagram(xml: str) -> str:
    """The architecture as built, inside the template's architecture-frame (x 10.7-25.3 in, y 5.5-19.7 in)."""
    if 'name="dg-' in xml:
        return xml
    for name in STARTER:
        xml = remove_shape(xml, name)
    d = Drawing(max(int(i) for i in re.findall(r'<p:cNvPr id="(\d+)"', xml)))
    row, rh = 7.55, 1.3  # main request row: top, height
    mid = row + rh / 2

    # Outside AWS
    d.node("users", 11.0, row, 2.0, rh, "Users", "browser", GREY_LINE)
    d.node("github", 11.0, 12.25, 2.0, rh, "GitHub Actions", "CI/CD", GREY_LINE)

    # AWS boundary
    d.rect("aws", 13.4, 5.75, 11.6, 8.2, fill="EEF4F9", line="8DA9C2", radius=1500)
    d.label("aws-label", 13.65, 5.88, 6.0, "AWS CLOUD  ·  us-east-1", pt=17, col="213A57")

    # Edge + identity column (global services, outside the VPC)
    d.node("cloudfront", 13.7, row, 2.2, rh, "CloudFront", "HTTPS", ORANGE)
    d.node("s3-web", 13.7, 9.25, 2.2, 1.1, "S3", "dashboard", GREY_LINE)
    d.node("cognito", 13.7, 10.6, 2.2, 1.1, "Cognito", "sign-in", GREY_LINE)

    # VPC with three subnet columns
    d.rect("vpc", 16.3, 6.35, 8.45, 5.4, line="8DA9C2", lw=1.5, dash="dash", radius=1500)
    d.label("vpc-label", 16.5, 6.45, 4.0, "VPC  ·  2 AZs", pt=15, col="213A57")
    for name, x, w, text in (("public", 16.45, 2.0, "PUBLIC"), ("private", 18.55, 4.0, "PRIVATE"), ("db", 22.65, 1.95, "DATABASE")):
        d.rect(f"subnet-{name}", x, 6.95, w, 4.65, fill="F4F7FA", line=None, radius=2500)
        d.label(f"subnet-{name}-label", x, 7.0, w, text, pt=13, align="ctr")
    d.node("alb", 16.6, row, 1.7, rh, "ALB", "path routing", ORANGE)
    d.node("rds", 22.75, row, 1.75, rh, "RDS", "PostgreSQL", NAVY)

    # EKS cluster with its workloads
    d.rect("eks", 18.7, 7.45, 3.7, 4.0, line=TEAL, lw=2.25, radius=3000)
    d.label("eks-label", 18.7, 7.55, 3.7, "EKS  ·  2 nodes", pt=17, col=TEXT, align="ctr")
    pods = [("Platform API", 0, 0), ("Worker", 1, 0), ("Apps + HPA", 0, 1), ("Backup / restore Jobs", 1, 1)]
    for text, cx, cy in pods:
        d.rect(f"pod-{cx}{cy}", 18.85 + cx * 1.75, 8.2 + cy * 1.55, 1.6, 1.35, fill="E6F1F3", line=None,
               lines=[(text, 15, True, TEAL)], radius=8000)

    # Supporting services, outside the VPC
    chips = [("ECR", "images"), ("Secrets Manager · KMS", "keys"), ("CloudWatch · SNS", "alerts"),
             ("SQS", "job queue"), ("S3", "backups"), ("CloudTrail · Budgets", "audit, cost")]
    for i, (title, role) in enumerate(chips):
        line = NAVY if title == "S3" else TEAL if title == "SQS" else GREY_LINE
        d.rect(f"svc-{i}", 13.7 + i * 1.86, 12.15, 1.74, 1.5, line=line, lw=2.25 if line != GREY_LINE else 1.5,
               lines=[(t, 15, True, TEXT) for t in title.split(" · ")] + [(role, 14, False, MUTED)])

    # Arrows: request path, dashboard, data, release
    d.arrow("a-users-cf", 13.05, mid, 13.65, mid)
    d.arrow("a-cf-alb", 15.95, mid, 16.55, mid)
    d.arrow("a-cf-s3", 14.8, row + rh + 0.03, 14.8, 9.2)
    d.arrow("a-alb-eks", 18.35, mid, 18.65, mid)
    d.arrow("a-eks-rds", 22.45, mid, 22.7, mid)
    d.arrow("a-eks-sqs", 20.12, 11.5, 20.12, 12.1)
    d.arrow("a-eks-s3", 21.98, 11.5, 21.98, 12.1)
    d.arrow("a-gh-ecr", 13.05, 12.9, 13.65, 12.9)
    return xml.replace("</p:spTree>", "".join(d.parts) + "</p:spTree>", 1)


def main(root: str) -> None:
    path = f"{root}/ppt/slides/slide1.xml"
    xml = open(path, encoding="utf8").read()
    for name, text in SLOT.items():
        xml = set_shape_text(xml, name, text)
    xml = draw_diagram(xml)
    open(path, "w", encoding="utf8", newline="").write(xml)
    print(f"filled {len(SLOT)} shapes")


if __name__ == "__main__":
    main(sys.argv[1])
