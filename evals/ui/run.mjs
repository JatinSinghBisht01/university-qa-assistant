/** Exercise the Streamlit UI and collect browser evidence for each scenario. */
import { spawnSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { chromium, firefox } from "playwright";

const here = dirname(fileURLToPath(import.meta.url));
const { values: cli } = parseArgs({
    options: {
        case: { type: "string", multiple: true },
        url: { type: "string", default: "http://127.0.0.1:8501" },
        output: { type: "string" },
        browser: { type: "string", default: "chromium" },
        channel: { type: "string" },
        timeout: { type: "string", default: "180" },
        list: { type: "boolean" },
        help: { type: "boolean" },
    },
});
if (cli.help) {
    console.log("Usage: node evals/ui/run.mjs [--case ID ...] [--url URL] [--output DIR] [--browser chromium|firefox] [--channel chrome] [--timeout SECONDS] [--list]");
    process.exit(0);
}
const timeout = Number(cli.timeout) * 1000;
if (!Number.isFinite(timeout) || timeout <= 0) throw new Error("Use a positive timeout in seconds.");
if (!["http:", "https:"].includes(new URL(cli.url).protocol)) throw new Error("Use an HTTP or HTTPS Streamlit URL.");
if (!["chromium", "firefox"].includes(cli.browser) || (cli.channel && cli.browser !== "chromium")) {
    throw new Error("Use chromium or firefox. --channel applies to Chromium only.");
}

async function loadJson(file) {
    return JSON.parse(await readFile(join(here, file), "utf8"));
}

const reference = (await loadJson("../qa_cases.json")).cases;
const relationshipCases = await loadJson("relationship_cases.json");
const scenarios = [...reference, ...relationshipCases];
const selected = cli.case ? scenarios.filter(({ id }) => cli.case.includes(id)) : scenarios;
if (cli.case?.some(id => !selected.some(scenario => scenario.id === id))) {
    throw new Error("Unknown case ID. Use MV-001 through MV-026 or REL-01 through REL-10.");
}
if (cli.list) {
    for (const scenario of selected) console.log(`${scenario.id}  ${scenario.question}`);
    process.exit(0);
}
const savedIds = new Set(reference.map(scenario => scenario.id));
const output = resolve(cli.output || join(here, "artifacts", new Date().toISOString().replace(/[:.]/g, "-")));
await mkdir(output, { recursive: true });
const manifestPath = join(output, "results.json");

async function submitQuestion(page, question, index) {
    const input = page.getByTestId("stChatInputTextArea");
    await input.fill(question);
    await input.press("Enter");
    const reply = page.getByTestId("stChatMessage")
        .filter({ has: page.getByTestId("stChatMessageAvatarAssistant") }).nth(index);
    await reply.getByText("Evaluate this reply", { exact: true }).waitFor();
    return reply;
}

async function openExpander(reply, title) {
    const heading = reply.locator("summary").filter({ hasText: title });
    if (await heading.count() && await heading.getAttribute("aria-expanded") !== "true") {
        if (!await heading.evaluate(element => element.parentElement.open)) await heading.click();
    }
}

async function runScenario(browser, scenario, result) {
    const context = await browser.newContext({ viewport: { width: 1240, height: 960 } });
    const page = await context.newPage();
    page.setDefaultTimeout(timeout);
    try {
        await page.goto(cli.url);
        let reply;
        for (const [index, question] of result.inputs.entries()) {
            result.stage = "answer";
            reply = await submitQuestion(page, question, index);
        }
        result.reply = await reply.getByTestId("stMarkdownContainer").first().innerText();
        await openExpander(reply, "Handbook sources");
        await reply.screenshot({ path: join(output, `${scenario.id}-answer.png`) });
        result.answer_screenshot = `${scenario.id}-answer.png`;

        result.stage = "grade";
        const sources = reply.locator("summary").filter({ hasText: "Handbook sources" });
        if (await sources.count() && await sources.evaluate(element => element.parentElement.open)) await sources.click();
        await openExpander(reply, "Evaluate this reply");
        if (result.reference_mode === "custom") {
            await reply.getByRole("textbox", { name: /Expected answer/ }).fill(scenario.expected_answer);
            if (result.expected_response !== "answer") {
                await reply.getByRole("combobox").click();
                await page.getByRole("option", { name: result.expected_response, exact: true }).click();
            }
        }
        await reply.getByRole("button", { name: "Grade saved reply" }).click();
        const dimensions = reply.getByTestId("stJson");
        const alert = reply.getByTestId("stAlert");
        await dimensions.or(alert).first().waitFor();
        if (await alert.isVisible()) throw new Error(await alert.innerText());
        const verdict = reply.getByTestId("stMarkdownContainer").filter({ hasText: /^(Pass|Fail)\b/ }).last();
        result.grade = await verdict.innerText();
        result.outcome = /^Pass\b/.test(result.grade) ? "pass" : "fail";
        await reply.screenshot({ path: join(output, `${scenario.id}-evaluation.png`) });
        result.evaluation_screenshot = `${scenario.id}-evaluation.png`;
        result.stage = "done";
    } catch (error) {
        result.outcome = "error";
        result.error = error.message;
        const file = `${scenario.id}-error.png`;
        await page.screenshot({ path: join(output, file), timeout: 5000 })
            .then(() => { result.error_screenshot = file; }).catch(() => {});
    } finally {
        await context.close();
    }
}

const run = {
    url: cli.url, browser: cli.browser, started_at: new Date().toISOString(),
    expected_cases: selected.length, results: [],
};
const save = () => writeFile(manifestPath, JSON.stringify(run, null, 2) + "\n");
await save();
let browser;
try {
    const browserType = cli.browser === "firefox" ? firefox : chromium;
    browser = await browserType.launch({ channel: cli.channel, timeout: Math.min(timeout, 30_000) });
    for (const scenario of selected) {
        const inputs = (scenario.history || []).filter(turn => turn.role === "user").map(turn => turn.content);
        inputs.push(scenario.question);
        const result = {
            id: scenario.id, scenario: scenario.type, inputs,
            expected_answer: scenario.expected_answer,
            expected_response: ["clarify", "unanswered"].includes(scenario.type) ? scenario.type : "answer",
            reference_mode: savedIds.has(scenario.id) && !scenario.history?.length ? "saved" : "custom",
        };
        await runScenario(browser, scenario, result);
        run.results.push(result);
        await save();
        console.log(`${result.id} ${result.outcome.toUpperCase()}`);
    }
} catch (error) {
    run.error = error.message;
    console.error(error.message.split("\n")[0]);
} finally {
    await browser?.close();
    await save();
}

const counts = Object.fromEntries(["pass", "fail", "error"].map(status =>
    [status, run.results.filter(result => result.outcome === status).length]));
console.log(`${counts.pass} passed, ${counts.fail} failed, ${counts.error} errors. Evidence: ${output}`);
const report = spawnSync(process.env.PYTHON || "python3", [join(here, "report.py"), manifestPath], { stdio: "inherit" });
if (report.error || report.status !== 0) {
    console.error("Word report generation failed. Run report.py with python-docx installed and the saved results.json.");
    process.exitCode = 2;
} else {
    process.exitCode = run.error || counts.error ? 2 : Number(Boolean(counts.fail));
}
