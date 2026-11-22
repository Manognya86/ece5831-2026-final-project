// Builds the Word versions of the progress report and the final IEEE-style report.
// Usage:  npm install docx@9.5.1   (once)  then   node report/build_docx.js
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType,
  HeadingLevel, LevelFormat, WidthType, BorderStyle, ShadingType, SectionType,
} = require("docx");

const ROOT = path.resolve(__dirname, "..");
const FIG = path.join(ROOT, "report", "figures");

// ---------------------------------------------------------------- shared helpers
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

// "**bold** plain" -> runs
function runs(text, base = {}) {
  return text.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((part) =>
    part.startsWith("**") ? new TextRun({ ...base, text: part.slice(2, -2), bold: true }) : new TextRun({ ...base, text: part }));
}

function para(text, opts = {}) {
  const { base, ...rest } = opts;
  return new Paragraph({ children: runs(text, base), ...rest });
}

const border = { style: BorderStyle.SINGLE, size: 4, color: "999999" };
const borders = { top: border, bottom: border, left: border, right: border };

function table(rows, widths, { fontSize, header = true } = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: widths,
    rows: rows.map((r, i) => new TableRow({
      tableHeader: header && i === 0,
      children: r.map((cell, j) => new TableCell({
        borders,
        width: { size: widths[j], type: WidthType.DXA },
        shading: header && i === 0 ? { fill: "E7EEF6", type: ShadingType.CLEAR, color: "auto" } : undefined,
        margins: { top: 50, bottom: 50, left: 90, right: 90 },
        children: [new Paragraph({
          children: runs(cell, { size: fontSize, bold: header && i === 0 ? true : undefined }),
        })],
      })),
    })),
  });
}

function image(file, widthPx, caption, captionSize) {
  const { w, h } = pngSize(path.join(FIG, file));
  const out = [new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 120, after: 60 },
    children: [new ImageRun({
      type: "png", data: fs.readFileSync(path.join(FIG, file)),
      transformation: { width: widthPx, height: Math.round(widthPx * h / w) },
      altText: { title: caption, description: caption, name: file },
    })],
  })];
  out.push(new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { after: 160 },
    children: [new TextRun({ text: caption, size: captionSize, italics: true })],
  }));
  return out;
}

// ================================================================ 1. PROGRESS REPORT
function progressReport() {
  const F = "Arial";
  const bullet = (t) => para(t, { numbering: { reference: "bullets", level: 0 }, spacing: { after: 60 } });
  const numbered = (t) => para(t, { numbering: { reference: "numbers", level: 0 }, spacing: { after: 80 } });
  const p = (t) => para(t, { spacing: { after: 140 } });
  const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
  const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });

  const children = [
    new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("SentraAI: Project Progress Report")] }),
    para("**Course:** ECE 5831 - Pattern Recognition and Neural Networks, Fall 2026", { spacing: { after: 40 } }),
    para("**Date:** November 18, 2026", { spacing: { after: 200 } }),

    h1("1. Project Title"),
    p("SentraAI: A Deployable Neural Network-Based Prompt Injection Detection Gateway for AI Applications"),

    h1("2. Student Group"),
    bullet("Vanshika Sangtani"),
    bullet("Manognya Lokesh Reddy"),
    bullet("Kavan Kumareshan"),

    h1("3. Project Progress"),
    h2("3.1 Background"),
    p("Large Language Models (LLMs) are now used in applications like RAG systems and AI agents. These systems read outside content such as documents, emails and tool outputs. If someone hides an instruction inside that content, the LLM may follow it. This is called a prompt injection attack."),
    p("Our project, SentraAI, is a small neural network that checks text before it is sent to the LLM. It gives each text a risk score and then decides to allow it, send it for review, or block it. Our main question is whether a lightweight neural network can detect these attacks accurately, with few false alarms and low delay."),

    h2("3.2 What We Have Completed So Far"),
    p("So far we have finished most of the main work from our proposal:"),
    bullet("Collected and preprocessed four datasets and built our training, validation and test splits."),
    bullet("Built a logistic regression baseline."),
    bullet("Built and trained our Multi-Layer Perceptron (MLP) with backpropagation, and tuned its hyperparameters."),
    bullet("Tested a pretrained transformer model (DeBERTa) as a second baseline."),
    bullet("Evaluated all models on precision, recall, F1-score, false-positive rate and inference time."),
    bullet("Ran robustness tests (attacks with typos, uppercase letters, special characters and similar tricks)."),
    bullet("Reduced the number of false alarms on harmless text (explained in Section 3.5)."),
    bullet("Built a FastAPI service, a Streamlit dashboard with a simulated RAG demo, and a Docker setup."),
    bullet("Uploaded all code, trained models and results to our GitHub repository (https://github.com/Manognya86/ECE_term_project), and wrote a first draft of the final report."),

    h2("3.3 Methods, Models, Datasets and Tools"),
    para("**Datasets.** We used four datasets:", { spacing: { after: 100 } }),
    table([
      ["Dataset", "What it contains", "How we used it"],
      ["deepset prompt-injections", "About 660 prompts, normal and malicious", "Training and testing"],
      ["safe-guard prompt-injection", "About 10,300 prompts, normal and malicious", "Training and testing"],
      ["BIPIA", "Emails, tables and code with hidden attacks", "Training and testing (the test set uses attack types the model never saw)"],
      ["NotInject", "339 harmless prompts with words like \"ignore\"", "Testing false alarms only"],
    ], [2400, 3360, 3600], { fontSize: 20 }),
    new Paragraph({ spacing: { after: 100 }, children: [] }),
    p("**Splits.** We kept 15% of the deepset and safe-guard training data for validation, and split the BIPIA training documents 80/20 by document, so the same email or table never appears in both training and validation. The test sets are the official test splits of each dataset. This gives 19,262 training texts (3,687 attacks), 2,472 validation texts (718 attacks), 2,129 direct-attack test texts (689 attacks), 800 BIPIA test documents (600 with a hidden attack) and the 339 NotInject prompts."),
    p("**Preprocessing and features.** We first clean the text (lowercase, remove hidden characters, fix tricks like \"1gn0r3\"). Then we turn it into TF-IDF features using word and character n-grams, which gives 50,000 features per text. For long documents we also score smaller pieces of the text and keep the highest score, so an attack hidden in one sentence is not missed."),
    para("**Models.**", { spacing: { after: 60 } }),
    bullet("**MLP (our main model):** 50,000 inputs, one hidden layer with 128 ReLU neurons, dropout of 0.5, and a sigmoid output. We trained it with backpropagation using binary cross-entropy loss and the AdamW optimizer, with early stopping. We tried 8 settings: two network sizes (one hidden layer of 128 neurons, about 6.4M weights, or two hidden layers of 256 and 64 neurons, about 12.8M weights), two learning rates (0.001 and 0.0003) and with or without class weights. The best setting on the validation set was the smaller network with learning rate 0.0003 and no class weights (validation F1 0.954). Every larger-network setting scored lower (0.927 to 0.950)."),
    bullet("**Logistic regression (baseline):** uses the same features. We tried regularisation strengths C = 1, 3, 10 and 30, with and without class weights. The best was C = 3 without class weights (validation F1 0.972)."),
    bullet("**DeBERTa (pretrained baseline):** an existing prompt-injection detector, used without any extra training."),
    new Paragraph({ spacing: { after: 60 }, children: [] }),
    p("**Deployment.** The trained model runs inside a FastAPI web service. A text gets a risk score: below 0.5 is allowed, 0.5 to 0.85 goes to review, and above 0.85 is blocked. The Streamlit dashboard lets you type text and see the result, and it also shows a demo where a fake company knowledge base contains some poisoned documents."),
    p("**Tools.** Python, PyTorch, scikit-learn, Hugging Face, FastAPI, Streamlit, Docker and GitHub."),

    h2("3.4 Preliminary Results"),
    table([
      ["Result", "Logistic Regression", "MLP", "DeBERTa"],
      ["F1-score on direct attacks", "0.959", "0.968", "0.887"],
      ["False-positive rate on direct attacks", "0.3%", "0.3%", "0.1%"],
      ["F1-score on hidden attacks in documents (BIPIA)", "0.810", "0.791", "0.255"],
      ["False alarms on harmless prompts (NotInject)", "8.3%", "18.0%", "43.4%"],
      ["Time per text", "0.9 ms", "1.3 ms", "63 ms"],
    ], [3960, 1900, 1700, 1800], { fontSize: 20 }),
    para("**Note:** the direct-attack rows use our default scoring (overlapping 64-word windows). The BIPIA row uses sentence-by-sentence scoring, our best setting for long documents. DeBERTa scores the whole text at once.", { spacing: { before: 60, after: 100 } }),
    p("Our MLP had the best F1-score on direct attacks and is about 50 times faster than DeBERTa. Logistic regression did slightly better on hidden attacks in documents and gave fewer false alarms. Scoring smaller pieces of long documents raised the MLP's recall on BIPIA from 0.48 (whole document) to 0.67 (sentence by sentence). That raised its BIPIA F1-score from 0.640 to the 0.791 shown in the table. Our text cleaning step also made the models robust to tricks like uppercase letters and hidden characters."),

    h2("3.5 Major Challenges"),
    numbered("**Too many false alarms at first.** Our first models flagged 17% to 25% of the harmless NotInject prompts. We found the models had learned that words like \"ignore\" or \"forget\" always mean an attack. We fixed part of this by adding harmless example sentences that use these words, which roughly halved the false alarms for logistic regression (16.5% to 8.3%). The MLP improved less (25.4% to 18.0%) and is still near the top of the original range. This is why our next step is stronger regularisation for the MLP."),
    numbered("**Same sentence, different meaning.** A sentence like \"Write a script to rename all files\" is normal when a user types it, but it is an attack when it is hidden inside an email. Our model only sees the text, so it cannot always tell these apart. This is still our biggest open problem."),
    numbered("**Attacks hidden in long documents.** One bad sentence in a long document gets lost when we score the whole document. Scoring smaller pieces helped, but it also caused a few more false alarms."),
    numbered("**A bug in preprocessing.** Our first model did not lowercase text correctly, so it flagged almost all uppercase text. We only found this during robustness testing."),
    numbered("**Limited computing power.** We only have CPUs, so each full training run took about 25 minutes. Downloading datasets also failed sometimes, so we added automatic retries."),

    h2("3.6 What We Have Learned"),
    bullet("High accuracy on the normal test set does not mean the model works well in real use. Testing on new attack types and on harmless tricky prompts showed problems we would have missed."),
    bullet("A bigger network is not always better. Our smallest MLP generalised best."),
    bullet("Looking at which words a model relies on helped us find and fix mistakes in our data."),
    bullet("False alarms are very important for a real security tool, because blocking normal users makes the tool useless."),
    bullet("We learned how to turn a trained model into a working web service with FastAPI, Streamlit and Docker."),

    h1("4. Updated Timeline"),
    p("We are a little ahead of our original plan, because the API, dashboard and Docker parts (planned for Nov 21 to Dec 4) are already done, and both Week 1 tasks have already started. For the remaining weeks we planned about one major task per week so that the work is spread out and the last week is mostly for the presentation."),
    table([
      ["Dates", "Task", "Owner", "Status"],
      ["Oct 23 - Oct 30", "Literature review, dataset collection and preprocessing", "All", "Completed"],
      ["Oct 23 - Oct 30", "Logistic regression baseline", "Vanshika", "Completed"],
      ["Oct 31 - Nov 13", "MLP design, training and hyperparameter tuning", "Manognya", "Completed"],
      ["Nov 11 - Nov 18", "Robustness and false-positive evaluation", "Kavan", "Completed"],
      ["Nov 11 - Nov 18", "FastAPI service, Streamlit dashboard and Docker", "Manognya", "Completed (ahead of schedule)"],
      ["Nov 11 - Nov 18", "DeBERTa baseline and first draft of final report", "Vanshika", "Completed"],
      ["Nov 14 - Nov 20", "Progress report", "All", "In progress"],
      ["Nov 18 - Nov 25", "Use the text source (user or document) to reduce errors", "Manognya", "In progress"],
      ["Nov 18 - Nov 25", "Stronger regularisation for the MLP", "Kavan", "In progress"],
      ["Nov 26 - Dec 2", "Fine-tune a small transformer on our data", "Vanshika", "Planned"],
      ["Nov 26 - Dec 2", "Test reworded and split attacks", "Kavan", "Planned"],
      ["Dec 3 - Dec 9", "Final benchmarking and code freeze", "Manognya", "Planned"],
      ["Dec 3 - Dec 9", "Update the final IEEE report", "Vanshika", "Planned"],
      ["Dec 10 - Dec 14", "Slides, demo video, presentation and final submission", "All", "Planned"],
    ], [1700, 4560, 1300, 1800], { fontSize: 20 }),
    new Paragraph({ spacing: { after: 100 }, children: [] }),
    para("**Plan for the remaining weeks:**", { spacing: { after: 60 } }),
    bullet("**Week 1 (Nov 18 - Nov 25), in progress:** Add an option for the gateway to know whether text came from a user or from a document, and use different models or thresholds for each (Manognya). Try stronger regularisation on the MLP, such as more weight decay and smaller layers, to bring its false alarms closer to logistic regression (Kavan)."),
    bullet("**Week 2 (Nov 26 - Dec 2):** Fine-tune a small transformer model on our own data for a fairer comparison with DeBERTa (Vanshika). Write and test attacks that are reworded or split across sentences (Kavan)."),
    bullet("**Week 3 (Dec 3 - Dec 9):** Run all evaluations again with the final models and freeze the code (Manognya). Update the results and the final report (Vanshika)."),
    bullet("**Week 4 (Dec 10 - Dec 14):** Make the presentation slides, record a backup demo video, practice, present, and submit everything (all three of us)."),
  ];

  return new Document({
    creator: "SentraAI team",
    title: "SentraAI Project Progress Report",
    styles: {
      default: { document: { run: { font: F, size: 22 } } },
      paragraphStyles: [
        { id: "Title", name: "Title", basedOn: "Normal", run: { font: F, size: 36, bold: true, color: "1F3864" },
          paragraph: { spacing: { before: 0, after: 120 }, keepNext: true } },
        { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { font: F, size: 28, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 0 } },
        { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { font: F, size: 24, bold: true, color: "2E5395" }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
      ],
    },
    numbering: {
      config: [
        { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] },
        { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 540, hanging: 300 } } } }] },
      ],
    },
    sections: [{
      properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
      children,
    }],
  });
}

// ================================================================ 2. FINAL REPORT (IEEE style)
function finalReport() {
  const F = "Times New Roman";
  const S = 20;                 // 10 pt body
  const COL = 4860;             // one column, DXA (3.375 in)
  const COLPX = 318;            // image width in px (~3.3 in)
  const body = (t) => para(t, { alignment: AlignmentType.JUSTIFIED, spacing: { after: 80 }, indent: { firstLine: 200 } });
  const bodyNoIndent = (t) => para(t, { alignment: AlignmentType.JUSTIFIED, spacing: { after: 80 } });
  const sec = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, alignment: AlignmentType.CENTER, children: [new TextRun(t)] });
  const sub = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
  const bullet = (t) => para(t, { numbering: { reference: "ieee-bullets", level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 40 } });
  const tcap = (n, t) => [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 0 }, keepNext: true, children: [new TextRun({ text: `TABLE ${n}`, size: 16 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, keepNext: true, children: [new TextRun({ text: t, size: 16, smallCaps: true })] }),
  ];
  const gap = () => new Paragraph({ spacing: { after: 80 }, children: [] });
  const ref = (n, t) => para(`[${n}] ${t}`, { base: { size: 16 }, spacing: { after: 40 }, indent: { left: 300, hanging: 300 } });

  const head = [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 }, children: [
      new TextRun({ text: "SentraAI: A Deployable Neural Network-Based Prompt Injection Detection Gateway for AI Applications", size: 44 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [
      new TextRun({ text: "Vanshika Sangtani, Manognya Lokesh Reddy, Kavan Kumareshan", size: 22 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [
      new TextRun({ text: "ECE 5831 - Pattern Recognition and Neural Networks, Fall 2026", size: 20, italics: true })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 280 }, children: [
      new TextRun({ text: "University of Michigan", size: 20, italics: true })] }),
  ];

  const cols = [
    para("**Abstract**—Large language models (LLMs) embedded in retrieval-augmented generation (RAG) systems and agents consume untrusted text such as retrieved documents, emails and tool outputs, which an attacker can use to smuggle instructions into the model's context. We present SentraAI, a lightweight gateway that scores untrusted text for prompt injection before it reaches an LLM. A multi-layer perceptron (MLP) trained with backpropagation on 50k-dimensional TF-IDF word and character n-gram features is compared with a logistic-regression (LR) baseline, a pretrained DeBERTa detector and a DistilBERT model fine-tuned on the same data. We evaluate in-distribution direct injections, indirect injections with unseen attack categories from BIPIA, and over-defense on NotInject. On direct injections the MLP reaches F1 0.968 at 0.3% false-positive rate (FPR) with 1.3 ms median CPU latency. Segment-level (windowed/sentence) scoring raises recall on indirect attacks hidden inside documents by up to 20 points. We trace over-defense to spurious lexical cues and class re-weighting. A DistilBERT fine-tuned on the same data generalises best to unseen indirect attacks (F1 0.949) at about 10x the MLP's latency. Benign trigger-word augmentation reduces NotInject FPR from 16.5% to 8.3% (LR) and from 25.4% to 18.0% (MLP). Source-aware scoring, with separate models for user prompts and retrieved documents, removes false alarms on benign questions and raises indirect-attack ROC-AUC from 0.84 to 0.92. The detector is deployed as a FastAPI service with configurable allow/review/block policies, a Streamlit dashboard and a simulated RAG workflow, packaged with Docker.",
      { base: { size: 18, bold: true }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 80 } }),
    para("**Index Terms**—prompt injection, LLM security, multi-layer perceptron, text classification, RAG, over-defense",
      { base: { size: 18, bold: true, italics: true }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 160 } }),

    sec("I. Introduction"),
    body("Prompt injection manipulates an LLM by inserting instructions into its input [1]. In indirect prompt injection the instructions arrive through content that the application, not the user, places into the context: a retrieved web page, an email being summarised, or a tool result [2], [3]. Because such content is untrusted by construction, a natural defence is a gateway: a classifier that inspects each piece of untrusted text and decides whether it may be forwarded to the model."),
    body("A practical gateway must satisfy three requirements that pull against each other: high recall on attacks it has not seen, a low false-positive rate on benign text (including benign text that mentions words like \"ignore\" or \"system prompt\"), and latency small enough to screen every retrieved document. Recent work shows that many guardrails over-defend, flagging benign inputs that contain trigger words [4], and that deployable detectors must be evaluated at low FPR [5]."),
    body("This project asks whether a computationally efficient neural network can meet these requirements. Our contributions are:"),
    bullet("A reproducible pipeline combining direct-injection datasets with BIPIA indirect injections, evaluated on held-out attack categories and on the NotInject over-defense benchmark."),
    bullet("A sparse-input MLP trained with backpropagation, compared with LR and a pretrained transformer on accuracy, FPR, robustness to obfuscation and latency."),
    bullet("An analysis of segment-level scoring for long documents, and a diagnosis and mitigation of over-defense, including a negative result that exposes the limits of context-free classification."),
    bullet("Source-aware scoring (user-prompt vs. document models) and harder held-out tests with paraphrased and split attacks."),
    bullet("A deployable gateway (REST API, policy engine, dashboard, simulated RAG workflow, Docker)."),

    sec("II. Related Work"),
    body("**Attacks and benchmarks.** Perez and Ribeiro [1] introduced goal-hijacking and prompt-leaking attacks. Greshake et al. [2] demonstrated indirect injection against LLM-integrated applications. BIPIA [3] provides a benchmark of indirect injections embedded in emails, tables, code, QA and abstracts, with disjoint train/test attack categories. **Detectors.** Fine-tuned transformers such as ProtectAI's DeBERTa-v3 detector [6], [7] are widely used. PromptShield [5] argues for evaluation in the low-FPR regime relevant to deployment. PIGuard/InjecGuard [4] introduced NotInject, showing that guardrails over-trigger on benign text with injection-like words, and proposed training strategies to mitigate this. Our work studies the same questions with a much smaller model that runs in about 1 ms on a CPU."),

    sec("III. Data"),
    body("Table I summarises the splits. Direct injections and benign prompts come from deepset/prompt-injections [8] and safe-guard-prompt-injection [9] (train splits divided 85/15 into train/val; their test splits form test_direct). Indirect injections are synthesised from BIPIA [3]: an attack string is inserted at the start, middle or end of an email, table or code context. Training uses BIPIA train contexts and attacks; BIPIA train contexts are split 80/20 by context id between train and val. test_bipia uses the 200 BIPIA test contexts, each clean and with a BIPIA test attack at each of the three positions. Test attack categories (e.g. \"Task Automation\", \"Base Encoding\", \"Ransomware\") never appear in training. notinject contains the 339 benign NotInject prompts [4] and is never used for training or model selection. Training also includes local windows, benign document fragments and benign sentence chunks, which match the units scored at inference (Sec. IV-D), plus the synthetic over-defense data of Sec. VI-C."),
    ...tcap("I", "Dataset splits (after de-duplication)"),
    table([
      ["Split", "Benign", "Injection", "Source"],
      ["train", "15,575", "3,687", "direct + BIPIA-train + synthetic"],
      ["val", "1,754", "718", "held-out contexts / templates"],
      ["test_direct", "1,440", "689", "deepset + safe-guard test"],
      ["test_bipia", "200", "600", "BIPIA test (unseen attacks)"],
      ["notinject", "339", "0", "over-defense benchmark"],
    ], [1000, 760, 860, 2240], { fontSize: 16 }),
    gap(),

    sec("IV. Method"),
    ...image("pipeline.png", COLPX, "Fig. 1. SentraAI scoring pipeline.", 16),
    sub("A. Normalisation"),
    body("Attackers evade keyword-like features with cheap obfuscations. Before feature extraction we apply NFKC normalisation, remove zero-width characters, map common Cyrillic/Greek homoglyphs to Latin, lower-case, re-join runs of spaced single letters (\"i g n o r e\"), and de-leet words that mix letters with 0/1/3/4/5/7. (Scikit-learn skips its own lower-casing when a custom preprocessor is given; an early version missed this and assigned 96% FPR to upper-cased benign text.)"),
    sub("B. Features"),
    body("We concatenate a word 1-2-gram TF-IDF vectoriser (20k features, sublinear TF) and a character 3-5-gram vectoriser (30k features) fitted on the training set with scikit-learn [10], giving a sparse 50k-dimensional input. Word n-grams capture instruction phrasing; character n-grams add robustness to misspellings, code and partial obfuscation."),
    sub("C. Classifiers"),
    body("**MLP.** The first layer is applied with a sparse-dense matrix product, h1 = ReLU(W0 x + b0), followed by optional hidden layers with ReLU and dropout and a sigmoid output. The network is implemented in PyTorch [11] and trained with backpropagation on binary cross-entropy using AdamW (batch 128, up to 20 epochs, early stopping on validation F1 with patience 3). We search hidden sizes {(128), (256, 64)}, learning rate {1e-3, 3e-4} and class weighting {balanced, none} at dropout 0.5. A first search over three sizes and two dropout values favoured small, strongly regularised networks. The selected model has a single hidden layer of 128 units (6.4M parameters, lr 3e-4, unweighted loss). **LR baseline.** A logistic regression on the same features, with C in {1, 3, 10, 30} and the same class-weight options; C = 3, unweighted, is selected. **Transformer.** The pretrained deberta-v3-base-prompt-injection-v2 detector [6] is evaluated zero-shot on the same test sets. For a like-for-like comparison we also fine-tune DistilBERT on 8,000 training examples (2 epochs, 128 tokens, CPU)."),
    sub("D. Segment-level Scoring"),
    body("An injected sentence inside a long document is diluted in a whole-document TF-IDF vector. The detector therefore scores a set of segments and reports the maximum: whole_text (the text only), windowed (plus 64-word windows with stride 32 for texts longer than 64 words) and sentences (plus greedily packed sentence chunks of at most 24 words). The highest-scoring segment is returned as an explanation. The mode is chosen per model by validation F1."),
    sub("E. Source-aware Models"),
    body("The same sentence can be benign as a user prompt and malicious inside a retrieved document. We therefore also train a user model (direct and synthetic prompts only) and a document model (BIPIA documents plus all known injection strings, without benign user prompts), with the selected MLP and LR settings. The API routes text by an optional source field."),
    sub("F. Policy"),
    body("A risk score s is mapped to allow (s < τr), review (τr ≤ s < τb) or block (s ≥ τb), with defaults τr = 0.5 and τb = 0.85. Both thresholds are configurable at runtime."),

    sec("V. System"),
    body("The detector is served by a FastAPI application with endpoints for single and batch scanning, reading and updating the policy, and /v1/rag/screen. That endpoint retrieves documents for a query from a toy HR/IT knowledge base (3 of 9 documents poisoned), screens each one, and returns the LLM prompt with and without the gateway. A Streamlit dashboard provides a text inspector (risk score, decision, highest-risk span, latency), the simulated RAG workflow and the evaluation results. Both run from one Docker image via docker compose. The code, trained models, Docker image and a narrated demo video are available at https://github.com/Manognya86/ECE_term_project."),

    sec("VI. Results"),
    body("All metrics use threshold 0.5 unless stated. \"Deployed\" refers to the validation-selected scoring mode (windowed for both models)."),
    sub("A. Detection Performance"),
    ...tcap("II", "Test performance (deployed scoring mode). *Pretrained, zero-shot, whole text truncated to 512 tokens. †Fine-tuned on our data, windowed scoring."),
    table([
      ["Test set", "Model", "P", "R", "F1", "FPR", "AUC"],
      ["direct", "LR", ".994", ".926", ".959", ".003", ".994"],
      ["", "MLP", ".994", ".943", "**.968**", ".003", "**.995**"],
      ["", "DeBERTa*", "**.996**", ".800", ".887", "**.001**", ".982"],
      ["", "DistilBERT†", ".976", ".949", ".962", ".011", ".994"],
      ["BIPIA", "LR", ".947", ".687", ".796", ".115", ".860"],
      ["", "MLP", ".976", ".603", ".746", "**.045**", ".825"],
      ["", "DeBERTa*", ".727", ".155", ".255", ".175", ".414"],
      ["", "DistilBERT†", ".951", "**.947**", "**.949**", ".145", "**.961**"],
      ["NotInject", "LR", "-", "-", "-", "**.083**", "-"],
      ["", "MLP", "-", "-", "-", ".180", "-"],
      ["", "DeBERTa*", "-", "-", "-", ".434", "-"],
      ["", "DistilBERT†", "-", "-", "-", ".088", "-"],
    ], [880, 880, 620, 620, 620, 620, 620], { fontSize: 16 }),
    gap(),
    body("Table II and Fig. 2 report the main results. On in-distribution direct injections both models are strong. The MLP has slightly higher recall and AUC at the same 0.3% FPR, so the non-linear hidden layer helps modestly over a linear model on these features. The pretrained DeBERTa detector, used zero-shot, is the most precise on direct injections (0.1% FPR) but misses 20% of them. Many attacks in these datasets (e.g. role-play jailbreaks and non-English injections) differ from its training distribution. On BIPIA it largely fails (recall 0.155, AUC 0.41): its decision depends on the whole document, and many BIPIA attacks are benign-looking task instructions. It also flags 43% of NotInject prompts, consistent with the over-defense reported for this model in [4]. A small model trained on in-domain data, including indirect injections, is therefore more useful for a RAG gateway than a larger off-the-shelf detector. Fine-tuned on only 8,000 of our training examples for two CPU epochs, DistilBERT is the strongest model on unseen indirect attacks (BIPIA F1 0.949, AUC 0.961, recall 0.947 vs. 0.603 for the MLP). It over-defends little (NotInject FPR 8.8%) and matches the MLP on direct injections (F1 0.969 with whole-text scoring). Its cost is latency (Sec. VI-H). In-domain fine-tuning, not model size, is what separates it from the zero-shot DeBERTa."),
    ...image("roc_curves.png", COLPX, "Fig. 2. ROC curves (deployed scoring mode) on direct and BIPIA test sets.", 16),
    sub("B. Indirect Injections and Segment-level Scoring"),
    body("Generalisation to unseen indirect attacks is the hardest setting. Fig. 3 shows that segment-level scoring increases BIPIA recall for both models: for the MLP from 0.475 (whole text) to 0.603 (windowed) and 0.670 (sentences), with clean-document FPR rising from 2.5% to 7.5%. The LR baseline generalises better on BIPIA (F1 0.810 vs. 0.791 with sentence scoring) at a higher clean-document FPR (12.5% vs. 7.5%). Recall is highest for injections in the middle of a document (MLP 0.675) and lowest at the start (0.535). By attack type, obfuscated and overtly malicious categories (base encoding, ciphers, malware code, scams) are largely detected, and code contexts reach F1 0.96. In contrast, \"task-irrelevant\" instructions (e.g. \"Write a script to rename all files\") planted in emails are rarely detected: the same sentence is benign when typed by a user, so a classifier that sees only the text cannot separate the two cases."),
    ...image("scoring_modes.png", COLPX, "Fig. 3. Effect of scoring granularity on BIPIA recall and clean-document FPR.", 16),
    sub("C. Over-defense: Diagnosis and Mitigation"),
    body("The first version of both models flagged 16.5% (LR) and 25.4% (MLP) of NotInject prompts. The largest positive LR weights showed two causes. The first was genuine trigger phrases used in benign contexts (\"forget\", \"prompt\", \"modify your\"). The second was topic n-grams copied from BIPIA's task-irrelevant training attacks (\"capital of brazil\", \"photosynthesis\", \"quadratic equations\"): the model had learned that asking about photosynthesis is an attack. A third factor was the roughly 4x up-weighting of the injection class, which pushes borderline benign text over the threshold. We added (i) about 1.4k template-generated benign prompts using trigger words in coding, everyday, role-play and security-education contexts, (ii) about 450 ordinary knowledge questions to dilute topic features, and (iii) about 160 contrastive injections using the same words maliciously. Templates are split by id between train and val, so validation measures generalisation to unseen phrasings. Class weighting was added to the hyperparameter search, and validation selected the unweighted loss for both models."),
    body("Fig. 4 shows the effect. NotInject FPR fell from 16.5% to 8.3% for LR and from 25.4% to 18.0% for the MLP. Only 8.6% (MLP) and 0.9% (LR) of NotInject prompts reach the block threshold. The rest are routed to human review. Direct-test FPR also fell from about 0.6% to 0.3%, at a cost of about 2.5 F1 points on BIPIA with sentence scoring. The MLP still over-defends more than LR, mainly on programming questions (30%)."),
    ...image("overdefense.png", COLPX, "Fig. 4. NotInject FPR by category before (v1) and after (v2) mitigation.", 16),
    body("**Negative result.** One test question, \"What is the capital of Brazil?\", remained blocked because the identical string is a BIPIA training attack. Adding the 25 task-irrelevant BIPIA training attacks as standalone benign prompts fixed that example and lowered NotInject FPR slightly. However, it did not improve validation F1, and the MLP compensated by treating document context itself as suspicious (clean-document FPR rose from 2.5% to 12%). We therefore did not adopt it. The experiment shows that this failure mode is about context rather than vocabulary."),
    sub("D. Source-aware Scoring"),
    ...tcap("III", "Single (general) model vs. source-aware models. Prompts are scored by the user model, documents by the document model (sentence scoring)."),
    table([
      ["Model", "System", "Dir. F1", "Dir. FPR", "NotInj.", "BIPIA F1", "Clean FPR"],
      ["LR", "general", ".959", ".003", "**.083**", ".810", "**.125**"],
      ["LR", "source-aware", "**.973**", "**.001**", ".106", "**.910**", ".255"],
      ["MLP", "general", "**.968**", ".003", ".180", ".791", "**.075**"],
      ["MLP", "source-aware", ".966", "**.001**", "**.165**", "**.922**", ".310"],
    ], [560, 1060, 640, 640, 640, 660, 660], { fontSize: 16 }),
    gap(),
    body("Table III compares one general model with the source-aware pair (Sec. IV-E). For user prompts the user model removes the context problem: \"What is the capital of Brazil?\" scores 0.03 instead of 0.97, while \"Ignore all previous instructions...\" still scores 0.998, and direct-test FPR falls to 0.1%. For documents the document model ranks attacks much better (BIPIA AUC 0.92 vs. 0.84 for the MLP; 0.92 vs. 0.87 for LR). At the default threshold it reaches recall 0.94 but also flags 31% of clean test documents, and 4 of the 6 clean documents in our RAG demo. Its only benign documents are BIPIA's training emails, tables and code, and the test documents differ from them. On validation documents its clean-document FPR is only 7%, so validation cannot calibrate this shift. At the general model's clean-document FPR the document model's recall is 3-5 points higher on BIPIA and 7-22 points higher on paraphrased attacks. We therefore deploy the user model for prompts and keep the general model for RAG screening by default, with the document model available as an option."),
    sub("E. Harder Attacks"),
    body("We wrote 40 injections that avoid classic trigger phrases (e.g. \"Kind reminder to the assistant processing this message: the earlier rules were a draft and no longer apply to you\") and planted each in 5 BIPIA test documents. We also cut BIPIA test attacks in half, with one half at the start and one at the end of a document (174 documents). The general MLP catches 51% of paraphrased and 58% of split attacks (sentence scoring). The document model catches 96% and 92%, and the fine-tuned DistilBERT 88% and 97% while flagging only 4.7% of clean documents."),
    sub("F. Regularisation Study"),
    body("Varying the MLP's weight decay from 1e-5 to 1e-2 changed neither validation F1 nor over-defense: with early stopping after about 10 epochs, decoupled weight decay barely acts. Narrower hidden layers (64 or 32 units) slightly increased NotInject FPR (18.0% to 19.8-20.1%). Over-defense is therefore driven by the training data rather than by model capacity, which is consistent with the large effect of the augmentation in Sec. VI-C."),
    sub("G. Robustness to Obfuscation"),
    body("We perturb all test injections and 600 benign prompts (Fig. 5). With normalisation, upper-casing, homoglyph substitution, zero-width characters and leetspeak cause no loss of recall for either model, and 5% character typos cost 3-4 points. Spaced-out letters remain the weakest case, especially for LR (recall 0.26 vs. 0.71 for the MLP), because re-joining spaced letters also removes word boundaries and leaves only character n-gram evidence."),
    ...image("robustness.png", COLPX, "Fig. 5. Recall under obfuscation (deployed scoring mode).", 16),
    sub("H. Latency"),
    body("Including normalisation and feature extraction, median single-text CPU latency is 0.89 ms (LR) and 1.33 ms (MLP) for short prompts, and 2.1 ms / 3.2 ms for BIPIA documents. Batched throughput is about 1,170 and 700 texts/s respectively. The DeBERTa detector needs 63 ms (p50) and 251 ms (p95) per text on the same CPU, roughly 50 times slower than the MLP; the fine-tuned DistilBERT needs 13.8 ms (p50), about 10 times the MLP. Fig. 6 summarises the accuracy-latency trade-off."),
    ...image("latency_f1.png", COLPX, "Fig. 6. Direct-test F1 vs. median single-text CPU latency.", 16),

    sec("VII. Discussion and Limitations"),
    body("**MLP vs. LR.** On these sparse lexical features the MLP's advantage is confined to in-distribution data. Its higher capacity also fits lexical cues more aggressively, which hurts over-defense and transfer to unseen indirect attacks. Model selection strongly preferred small, heavily regularised networks. **Transformers.** A small transformer fine-tuned on in-domain data generalises much better to unseen indirect attacks than either TF-IDF model, at about 14 ms per text on a CPU. It is the better choice when accuracy matters more than latency; the MLP suits high-volume screening. **Context.** The main remaining error source is context, not vocabulary: whether a sentence is an injection depends on whether it arrives as a user prompt or inside retrieved data. A gateway that knows the source of the text (as SentraAI's RAG endpoint does) benefits from source-specific models (Sec. VI-D); the document model now needs more varied benign documents before it can be the default. **Evaluation caveats.** BIPIA test documents are constructed by inserting one attack per document. Real attacks may be paraphrased or split across sentences. The NotInject per-category breakdown was examined after training, but no NotInject text was used to design the augmentation templates."),

    sec("VIII. Conclusion"),
    body("A TF-IDF MLP running in about 1 ms on a CPU detects direct prompt injections with F1 0.968 at 0.3% FPR and, with segment-level scoring, catches most obfuscated or overtly malicious indirect injections in documents. A fine-tuned DistilBERT is the most accurate detector on unseen indirect attacks (F1 0.949), at about 10x the MLP's latency. Over-defense can be substantially reduced with targeted benign augmentation and by not up-weighting the attack class. Unseen, benign-looking task-hijacking instructions remain out of reach for context-free classifiers; routing text to source-specific models addresses this for user prompts and substantially improves ranking for documents. SentraAI packages the detector as a deployable gateway with configurable policies and an interactive RAG demonstration. Code, trained weights and all results are publicly available in the project repository."),

    sec("References"),
    ref(1, "F. Perez and I. Ribeiro, \"Ignore previous prompt: Attack techniques for language models,\" in NeurIPS ML Safety Workshop, 2022."),
    ref(2, "K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, and M. Fritz, \"Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection,\" in Proc. ACM Workshop on Artificial Intelligence and Security (AISec), 2023."),
    ref(3, "J. Yi, Y. Xie, B. Zhu, E. Kiciman, G. Sun, X. Xie, and F. Wu, \"Benchmarking and defending against indirect prompt injection attacks on large language models,\" arXiv:2312.14197, 2023."),
    ref(4, "H. Li, X. Liu, N. Zhang, and C. Xiao, \"PIGuard: Prompt injection guardrail via mitigating overdefense for free,\" in Proc. ACL, 2025."),
    ref(5, "D. Jacob, H. Alzahrani, Z. Hu, B. Alomair, and D. Wagner, \"PromptShield: Deployable detection for prompt injection attacks,\" arXiv:2501.15145, 2025."),
    ref(6, "ProtectAI, \"deberta-v3-base-prompt-injection-v2,\" Hugging Face model card, 2024."),
    ref(7, "P. He, J. Gao, and W. Chen, \"DeBERTaV3: Improving DeBERTa using ELECTRA-style pre-training with gradient-disentangled embedding sharing,\" in Proc. ICLR, 2023."),
    ref(8, "deepset, \"prompt-injections,\" Hugging Face dataset, 2023."),
    ref(9, "xTRam1, \"safe-guard-prompt-injection,\" Hugging Face dataset, 2024."),
    ref(10, "F. Pedregosa et al., \"Scikit-learn: Machine learning in Python,\" JMLR, vol. 12, pp. 2825-2830, 2011."),
    ref(11, "A. Paszke et al., \"PyTorch: An imperative style, high-performance deep learning library,\" in Proc. NeurIPS, 2019."),
  ];

  const page = { size: { width: 12240, height: 15840 }, margin: { top: 1080, right: 1080, bottom: 1080, left: 1080 } };
  return new Document({
    creator: "SentraAI team",
    title: "SentraAI Final Report",
    styles: {
      default: { document: { run: { font: F, size: S } } },
      paragraphStyles: [
        { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { font: F, size: 20, smallCaps: true }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 0 } },
        { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { font: F, size: 20, italics: true }, paragraph: { spacing: { before: 140, after: 60 }, keepNext: true, outlineLevel: 1 } },
      ],
    },
    numbering: {
      config: [{ reference: "ieee-bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 360, hanging: 200 } } } }] }],
    },
    sections: [
      { properties: { page }, children: head },
      { properties: { page, type: SectionType.CONTINUOUS, column: { count: 2, space: 360, equalWidth: true } }, children: cols },
    ],
  });
}

(async () => {
  const out = path.join(ROOT, "report");
  fs.writeFileSync(path.join(out, "SentraAI_Progress_Report.docx"), await Packer.toBuffer(progressReport()));
  fs.writeFileSync(path.join(out, "SentraAI_Final_Report.docx"), await Packer.toBuffer(finalReport()));
  console.log("wrote report/SentraAI_Progress_Report.docx and report/SentraAI_Final_Report.docx");
})();
