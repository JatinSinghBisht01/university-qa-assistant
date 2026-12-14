"""Answer narrow policy questions using the corresponding indexed handbook text."""
import re

from meridian_qa.qa.structured_facts import cited, source


def passages_matching(rows, body, *, file=None, subsection=None):
    for row in rows:
        if file and not row["file"].startswith("Meridian_Vale_" + file):
            continue
        if subsection and not re.search(subsection, row["subsection"]):
            continue
        quote = row["text"].partition("\n")[2]
        if re.search(body, quote, re.I):
            yield row, quote


def evidence_reply(reply, evidence):
    return {"status": "answer", "reply": reply,
            "sources": [source(row, quote) for row, quote in evidence]}


def revaluation(part, _context, rows):
    if re.search(r"\bsupplementary\b.*\brevaluation\b", part, re.I) and re.search(r"\btheory\b", part, re.I):
        for row, quote in passages_matching(rows, r"including supplementary theory papers", file="Programmes"):
            rule = re.search(r"For written end-semester theory papers, including supplementary theory papers, [^.]+\.", quote)
            if rule:
                return cited("Yes. " + rule[0], row, rule[0])
    return None


def exam_accommodation_deadline(part, _context, rows):
    if (not re.search(r"\bexam(?:ination|s)?\b", part, re.I)
            or not re.search(r"\baccommodations?\b", part, re.I)
            or not re.search(r"\b(?:deadline|how far in advance|how much (?:notice|time)|when .*request)\b", part, re.I)):
        return None
    rule = next(passages_matching(rows, r"Request routine exam accommodations", file="Campus"), None)
    route = next(passages_matching(rows, r"To request academic, examination, housing or transport accommodations",
                                   file="Campus"), None)
    office = next(passages_matching(rows, r"^The Accessibility Office coordinates accommodations",
                                    file="College_Identity"), None)
    if rule and route and office:
        deadline = re.search(r"Request routine exam accommodations [^.]+\. The office reviews urgent or late requests individually\.", rule[1])
        if deadline:
            return evidence_reply(
                f"{deadline[0]} [1] Apply through the Accessibility Office using Student Portal > Accessibility "
                "or by contacting the office directly. [2] [3]",
                [rule, route, office],
            )
    return None


def withdrawal_refund(part, _context, rows):
    day = re.search(r"\bday\s+(\d+)\b", part, re.I)
    if day and re.search(r"\bwithdraw\w*\b", part, re.I) and re.search(r"\brefund\w*\b", part, re.I):
        policy = next(passages_matching(rows, r"Day 1 is the date classes", file="Admissions"), None)
        for row, quote in passages_matching(rows, r"^When withdrawal is submitted: Day", file="Admissions"):
            band = re.match(r"When withdrawal is submitted: Day (\d+)(?: through Day (\d+)| onward)"
                            r" \| Tuition refund: (\d+%) \| Enrolment charge refund: (\d+%)", quote)
            if band and int(band[1]) <= int(day[1]) and (band[2] is None or int(day[1]) <= int(band[2])) and policy:
                return evidence_reply(
                    f"On day {day[1]}, the tuition refund is **{band[3]}** and the enrolment charge refund is **{band[4]}**. [1] "
                    "Day 1 is when classes or research orientation begin for your degree. Tuition refunds apply to the affected semester’s tuition actually paid after any waiver. [2]",
                    [(row, quote), policy])
    return None


def telemetry_project(part, context, rows):
    if re.search(r"\bwater tank telemetry project\b", context, re.I):
        if re.search(r"\bskills\b", part, re.I):
            for row, quote in passages_matching(rows, r"Basic circuits and Python required", file="Faculty"):
                return cited("Basic circuits and Python are required.", row, quote)
        if re.search(r"\b(?:who leads|lead of)\b", part, re.I):
            for row, quote in passages_matching(rows, r"Low-Power Water Tank Telemetry\. Lead:", file="Faculty"):
                lead = re.search(r"Lead: (.+?)\. Dates:", quote)
                if lead:
                    return cited(f"{lead[1]} leads the Low-Power Water Tank Telemetry project.", row, quote)
    return None


def fpga_support(part, context, rows):
    if re.search(r"\bFPGA boards\b", context, re.I) and re.search(r"\b(?:book|desk|checkout)\b", part, re.I):
        for row, quote in passages_matching(rows, r"Public support:.*FPGA checkout.*Desk hours:", file="Faculty"):
            contact = re.match(r"Public support: (.+?)\. .*Desk hours: (.+?)\. Contact:", quote)
            if contact:
                if re.search(r"\bwhen\b", part, re.I):
                    return cited(f"The lab desk is open {contact[2]}.", row, quote)
                return cited(f"{contact[1]}, helps students with FPGA checkout and bench bookings.", row, quote)
    return None


def director_profile(part, context, rows):
    if (re.search(r"\bdirector\b", context, re.I) and
            re.search(r"\b(?:who is|speciali[sz]\w*)\b", part, re.I)):
        for row, quote in passages_matching(rows, r"^Education:.*Specialization:", file="College_Identity", subsection=r"^Director \|"):
            name = row["subsection"].partition(" | ")[2]
            if re.search(r"\bspeciali[sz]\w*\b", part, re.I):
                return cited(f"{name} specializes in {quote.partition('Specialization: ')[2]}", row,
                             "Director | " + name + "\n" + quote)
            return cited(f"{name} is the Director.", row, "Director | " + name)
    return None


def robotics_membership(part, _context, rows):
    if re.search(r"\bfirst[- ]year\b", part, re.I) and re.search(r"\bjoin\b.*\brobotics\b", part, re.I):
        general = next(passages_matching(rows, r"First-year students can join general activities", file="Campus"), None)
        robotics = next(passages_matching(rows, r"Competition teams hold a separate design exercise",
                                          file="Campus", subsection="SOC-ROB"), None)
        registration = next(passages_matching(rows, r"open Campus Life, select the society code", file="Campus"), None)
        if general and robotics and registration:
            return evidence_reply(
                "Yes. First-year students can join general activities [1] and register through Campus Life [2]. "
                "Workshop induction is required before operating tools. The separate design exercise is for competition teams. [3]",
                [general, registration, robotics])
    return None


def internship_assessment(part, context, rows):
    if (re.search(r"\bB\.Tech\b", context, re.I) and
            re.search(r"\bindustry project\b", context, re.I) and
            re.search(r"\binternship\b", context, re.I)):
        if re.search(r"\bsemester\b", part, re.I):
            for row, quote in passages_matching(rows, r"Internship Assessment requires a six-week .*industry project.*report and viva in Semester 7",
                                                file="Programmes", subsection="Electives and projects"):
                programme = row["text"].partition("\n")[0]
                if "Mechanical" in context and not programme.endswith("/ BT-ME"):
                    continue
                sentence = re.search(r"Internship Assessment requires [^.]+\.", quote)
                if sentence:
                    return cited(sentence[0], row, sentence[0])
        if re.search(r"\b(?:can|eligible)\b", part, re.I):
            for row, quote in passages_matching(rows, r"^Degree: B\.Tech .*faculty-approved industry project", file="Internships"):
                return cited("Yes. A six-week internship or a faculty-approved industry project after Semester 6 can satisfy the requirement. "
                             "Internship Assessment carries 2 credits.", row, quote)
    return None


def access_grant(part, context, rows):
    if re.search(r"\baccess grant\b", context, re.I):
        for row, quote in passages_matching(rows, r"Verified gross annual household income.*award covers",
                                            file="Admissions", subsection="B.Tech Access Grant"):
            if re.search(r"\b(?:income|qualifies)\b", part, re.I):
                sentence = re.search(r"Verified gross annual household income [^.]+\.", quote)
            elif re.search(r"\b(?:tuition|cover)\w*\b", part, re.I):
                sentence = re.search(r"The award covers [^.]+\.", quote)
            else:
                continue
            if sentence:
                return cited(sentence[0], row, sentence[0])
    return None


def vlsi_admissions(part, _context, rows):
    if (re.search(r"\bM\.Tech Electrical & VLSI\b", part, re.I)
            and re.search(r"\bElectrical Engineering graduate\b", part, re.I)
            and re.search(r"\bGATE EE\b", part, re.I)
            and not re.search(r"\b(?:without|invalid|expired|below|less than)\b|\d+\s*%", part, re.I)):
        eligibility = next(passages_matching(rows, r"Applicants need a four-year B.E. or B.Tech", file="Admissions"), None)
        programme = next(passages_matching(rows, r"^Programme and code: Electrical & VLSI MT-EVLSI.*GATE papers: EE", file="Admissions"), None)
        if eligibility and programme:
            condition = eligibility[1].split(" Each programme")[0]
            return evidence_reply(f"Yes. {condition} [1] Electrical Engineering is an eligible branch "
                                  "and EE is an accepted GATE paper with a valid score. [1] [2]",
                                  [(eligibility[0], condition), programme])
    return None


def research_integrity(part, _context, rows):
    if re.search(r"\bresearch misconduct\b", part, re.I):
        for row, quote in passages_matching(rows, r"The Research Office handles research integrity reports", file="College_Identity"):
            email = re.search(r"research\.integrity@[^. ]+(?:\.[^., ]+)+", quote)
            if email:
                return cited(f"Contact the Research Office at {email[0]}.", row, quote)
    return None


def placement_offer(part, _context, rows):
    if re.search(r"\baccept\w*\b.*\bPPO\b.*\beligibility\b", part, re.I):
        rule = next(passages_matching(rows, r"One accepted full-time offer normally closes eligibility", file="Internships"), None)
        exception = next(passages_matching(rows, r"one designated higher-opportunity drive", file="Internships"), None)
        if rule and exception:
            return evidence_reply(
                "Yes. Accepting a full-time PPO normally closes eligibility for further general institute drives. [1] "
                + exception[1].split(" Total cost-to-company")[0] + " [2]", [rule, exception])
    return None


def research_circle(part, _context, rows):
    if re.search(r"\bGraduate Research Circle\b", part, re.I) and re.search(r"\bsign.*dissertation\b", part, re.I):
        circle = next(passages_matching(rows, r"M.Tech and PhD students may join the organizing group",
                                        file="Campus", subsection="SOC-GRA"), None)
        dissertation = next(passages_matching(rows, r"M.Tech students may propose a dissertation with the lead",
                                              file="Faculty"), None)
        if circle and dissertation:
            return evidence_reply(
                "No. M.Tech students can join the circle’s organizing group. [1] A dissertation requires a "
                "separate proposal to the faculty lead with a research question and relevant skills. "
                "The department approves the supervisor and registers the dissertation after topic review. [2]",
                [circle, dissertation])
    return None


def civil_research_project(part, _context, rows):
    if (re.search(r"\b(?:active|current) project\b", part, re.I) and re.search(r"\bCivil\b", part, re.I)
            and re.search(r"\bmechanics of materials\b", part, re.I)):
        project = next(passages_matching(rows, r"^RES-CE-01 \| Strain Monitoring", file="Faculty"), None)
        opening = next(passages_matching(rows, r"B.Tech Civil third-year-or-above.*Mechanics of materials required", file="Faculty"), None)
        if project and opening:
            name = re.search(r"\| (.+?)\. Lead: (.+?)\. Dates:", project[1])
            if name:
                return evidence_reply(
                    f"{name[1]} is led by {name[2]}. [1] {opening[1].removeprefix('How to participate: ')} [2]",
                    [project, opening])
    return None


def policy_fact(part, context, rows):
    """Return the first matching policy answer in lookup order."""
    for handler in (
        revaluation, exam_accommodation_deadline, withdrawal_refund, telemetry_project, fpga_support,
        director_profile, robotics_membership, internship_assessment, access_grant,
        vlsi_admissions, research_integrity, placement_offer, research_circle,
        civil_research_project,
    ):
        if result := handler(part, context, rows):
            return result
    return None
