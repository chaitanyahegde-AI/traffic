// Builds the IEEE-style conference paper for the NammaRoute project.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType,
  WidthType, BorderStyle, ShadingType, SectionType, Tab, TabStopType, LevelFormat, VerticalAlign,
} = require("docx");

const DIR = process.argv[2];
const OUT = process.argv[3];
const FIG = (f) => path.join(DIR, "figs", f);
const FONT = "Times New Roman";
const COL = 5040; // column width in DXA (3.5 in)

// ---------- inline markup: **bold**, //italic//, _{sub}, ^{sup}
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|\/\/[^/]+\/\/|_\{[^}]+\}|\^\{[^}]+\})/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), font: FONT, ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), font: FONT, ...base, bold: true }));
    else if (t.startsWith("//")) out.push(new TextRun({ text: t.slice(2, -2), font: FONT, ...base, italics: true }));
    else if (t.startsWith("_{")) out.push(new TextRun({ text: t.slice(2, -1), font: FONT, ...base, subScript: true }));
    else out.push(new TextRun({ text: t.slice(2, -1), font: FONT, ...base, superScript: true }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), font: FONT, ...base }));
  return out;
}

const body = (text, opts = {}) => new Paragraph({
  children: runs(text, { size: 20 }), alignment: AlignmentType.JUSTIFIED,
  indent: opts.noIndent ? undefined : { firstLine: 202 }, spacing: { after: 0, line: 240 },
});

const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"];
let secNo = 0, subNo = 0;
const H1 = (t) => {
  subNo = 0;
  return new Paragraph({
    children: [new TextRun({ text: `${ROMAN[secNo++]}. ${t}`, font: FONT, size: 20, smallCaps: true })],
    alignment: AlignmentType.CENTER, spacing: { before: 200, after: 100 }, keepNext: true,
  });
};
const H2 = (t) => new Paragraph({
  children: [new TextRun({ text: `${String.fromCharCode(65 + subNo++)}. ${t}`, font: FONT, size: 20, italics: true })],
  spacing: { before: 120, after: 60 }, keepNext: true,
});

let eqNo = 0;
const EQ = (parts) => new Paragraph({
  children: [new TextRun({ children: [new Tab()], font: FONT, size: 20 }), ...runs(parts, { size: 20, italics: false }),
    new TextRun({ children: [new Tab(), `(${++eqNo})`], font: FONT, size: 20 })],
  tabStops: [{ type: TabStopType.CENTER, position: COL / 2 }, { type: TabStopType.RIGHT, position: COL }],
  spacing: { before: 80, after: 80 },
});

let figNo = 0;
function figure(file, caption, widthIn = 3.3) {
  const buf = fs.readFileSync(file);
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  const px = Math.round(widthIn * 96);
  return [
    new Paragraph({
      children: [new ImageRun({ type: "png", data: buf, transformation: { width: px, height: Math.round(px * h / w) },
        altText: { title: `Fig. ${figNo + 1}`, description: caption, name: path.basename(file) } })],
      alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
    }),
    new Paragraph({
      children: runs(`Fig. ${++figNo}.  ${caption}`, { size: 16 }), alignment: AlignmentType.JUSTIFIED,
      spacing: { after: 160 },
    }),
  ];
}

let tabNo = 0;
const thin = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
function table(title, header, rows, widths) {
  const total = widths.reduce((a, b) => a + b, 0);
  const cell = (t, i, isHead, isLast) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    margins: { top: 30, bottom: 30, left: 70, right: 70 },
    verticalAlign: VerticalAlign.CENTER,
    borders: { top: isHead ? thin : none, bottom: isHead || isLast ? thin : none, left: none, right: none },
    shading: isHead ? { type: ShadingType.CLEAR, color: "auto", fill: "EDEDED" } : undefined,
    children: [new Paragraph({ children: runs(t, { size: 15, bold: isHead }), keepNext: !isLast, alignment: i === 0 ? AlignmentType.LEFT : AlignmentType.CENTER })],
  });
  return [
    new Paragraph({ children: [new TextRun({ text: `TABLE ${ROMAN[tabNo++]}`, font: FONT, size: 16 })], alignment: AlignmentType.CENTER, spacing: { before: 160, after: 0 }, keepNext: true }),
    new Paragraph({ children: [new TextRun({ text: title, font: FONT, size: 16, smallCaps: true })], alignment: AlignmentType.CENTER, spacing: { after: 60 }, keepNext: true }),
    new Table({
      width: { size: total, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
      rows: [new TableRow({ tableHeader: true, children: header.map((t, i) => cell(t, i, true, false)) }),
        ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((t, i) => cell(t, i, false, ri === rows.length - 1)) }))],
    }),
    new Paragraph({ children: [], spacing: { after: 100 } }),
  ];
}

// ---------------------------------------------------------------- content
const front = [
  new Paragraph({
    children: [new TextRun({ text: "NammaRoute: Time-Aware Congestion Prediction and Fastest-Route Planning for Indian Metropolitan Corridors Using Gradient-Boosted Trees", font: FONT, size: 48 })],
    alignment: AlignmentType.CENTER, spacing: { after: 240 },
  }),
  new Paragraph({ children: runs("[Author Name]", { size: 22 }), alignment: AlignmentType.CENTER }),
  new Paragraph({ children: runs("//Department of [Department], [College Name]//", { size: 20 }), alignment: AlignmentType.CENTER }),
  new Paragraph({ children: runs("//[City], India//", { size: 20 }), alignment: AlignmentType.CENTER }),
  new Paragraph({ children: runs("[email address]", { size: 20 }), alignment: AlignmentType.CENTER, spacing: { after: 300 } }),
];

const P = [];
const add = (...xs) => xs.flat().forEach((x) => P.push(x));

add(new Paragraph({
  children: [new TextRun({ text: "Abstract", font: FONT, size: 18, bold: true, italics: true }),
    new TextRun({ text: "—Recurring congestion on arterial corridors in Bengaluru, Mumbai and Delhi follows strong daily and weekly rhythms, yet common map tools choose routes by distance and give commuters little sense of how conditions change with departure time. This paper presents NammaRoute, a software-only web system that classifies hourly congestion into four levels and plans the fastest, rather than the shortest, route across the Bengaluru road network. Fifty corridors, forty of them in Bengaluru, are modelled with an hourly dataset of 656,400 records spanning eighteen months. Three classifiers are compared under a strictly chronological train, validation and test split: a historical-average baseline, a Random Forest and an XGBoost model. On a held-out period of twelve weeks, XGBoost reaches a macro-averaged F1-score of 0.910 and an accuracy of 0.933, against 0.665 and 0.809 for the baseline, and raises recall on the rare Severe class from 0.35 to 0.88. A volume-to-capacity feature drawn from traffic engineering proves to be the most informative input and keeps the Random Forest accurate as corridors are added. The selected model also drives a time-dependent edge-cost function on an OpenStreetMap road graph, so that Dijkstra’s algorithm can contrast travel-time-optimal and distance-optimal paths for any origin and destination. The system is built with Flask, SQLite and open-source libraries, is covered by 29 automated tests, and is designed to accept measured sensor data in place of the simulated records used here.", font: FONT, size: 18, bold: true })],
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 },
}));
add(new Paragraph({
  children: [new TextRun({ text: "Index Terms", font: FONT, size: 18, bold: true, italics: true }),
    new TextRun({ text: "—traffic congestion prediction, gradient boosting, random forest, intelligent transportation systems, shortest path, OpenStreetMap, time-series evaluation.", font: FONT, size: 18, bold: true })],
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 },
}));

// I. Introduction
add(H1("Introduction"));
add(body("Indian metropolitan areas have grown faster than their road networks. Junctions such as Silk Board in Bengaluru, the Western Express Highway in Mumbai and ITO in Delhi slow to a crawl at almost the same hours each working day, while the same roads move freely late at night and on most weekend mornings. Because this pattern repeats, much of the congestion a commuter meets is predictable in advance."));
add(body("Most consumer navigation tools present a single suggested route and an estimate for the present moment. They do not explain how congestion will look at a chosen future hour, nor whether a slightly longer road would be quicker at that time. Public agencies, in turn, need simple evidence about which corridors and which hours deserve attention."));
add(body("This work addresses both needs with one system. Its contributions are: (i) a four-level congestion classifier for fifty named corridors that uses calendar, rainfall, volume and volume-to-capacity features; (ii) an evaluation protocol that tests every model only on a later period than it was trained on, which avoids the optimistic bias of random splits; (iii) a route planner that uses the classifier’s output to weight a city-scale road graph, so that fastest and shortest paths can be compared for any departure hour; and (iv) a complete, tested web application that packages these parts for non-expert users."));
add(body("The rest of the paper is organised as follows. Section II reviews related work. Section III describes the system design, and Section IV the data and methods. Section V covers implementation and testing. Section VI reports results, Section VII lists the practical problems met during development, and Section VIII discusses limitations before Section IX concludes."));

// II. Related work
add(H1("Related Work"));
add(body("Short-term traffic forecasting has a long history. Williams and Hoel [10] modelled freeway flow as a seasonal ARIMA process and showed that weekly periodicity is a dominant signal. Vlahogianni //et al.// [14] surveyed the field and noted a shift from purely statistical models towards data-driven learners able to absorb many explanatory variables."));
add(body("Among data-driven methods, tree ensembles remain strong baselines for tabular data. Random Forests [1] average many decorrelated decision trees, while gradient-boosted trees such as XGBoost [2] add trees sequentially to correct earlier errors and scale well to large tables. Deep models, for example stacked autoencoders [9] and diffusion convolutional recurrent networks evaluated on the METR-LA and PEMS-BAY loop-detector datasets [8], capture spatial correlation between sensors but need dense sensor coverage that most Indian corridors lack."));
add(body("For routing, Dijkstra’s algorithm [3] finds a least-cost path in a graph with non-negative edge weights. OpenStreetMap [5] provides openly licensed road geometry worldwide, and the OSMnx library [4] converts it into routable graphs. Travel time on a congested link is often estimated with the Bureau of Public Roads volume-delay function [7]. Finally, Bergmeir and Benítez [13] showed that the way time-ordered data is split strongly affects reported accuracy, which motivates the chronological protocol used here."));

// III. System design
add(H1("System Design"));
add(H2("Requirements and Stakeholders"));
add(body("Requirements were gathered from the viewpoints of the main stakeholders [11]. Commuters, the end users, need a congestion estimate and the quickest route for a planned departure. Traffic police and planners need corridor rankings and peak-hour views. The academic evaluators need a sound process and honest reporting of results. Non-functional requirements included offline operation after setup, response within a few seconds, use on phone-sized screens, and clear labelling of simulated data."));
add(H2("Architecture"));
add(body("The system follows a three-tier design, shown in Fig. 1. The browser tier renders server-side templates and calls a JSON API. The application tier, written in Python with Flask, hosts the prediction service, the router and the report generators. The data tier stores corridor metadata, hourly records and every prediction in SQLite, alongside the trained model file and a compressed road graph built once from OpenStreetMap."));
add(figure(FIG("fig1_architecture.png"), "Three-tier architecture of NammaRoute. The road network is downloaded once from OpenStreetMap and stored locally."));
add(H2("Technology Stack"));
add(body("Table I lists the technologies used in each layer. All components are open source, so the system runs on an ordinary laptop without licence costs."));
add(table("Technology Stack", ["Layer", "Technologies"], [
  ["Frontend", "HTML, Tailwind CSS, JavaScript, Chart.js, Leaflet"],
  ["Backend", "Python 3, Flask"],
  ["Machine learning", "pandas, NumPy, scikit-learn, XGBoost"],
  ["Database", "SQLite"],
  ["Routing", "OpenStreetMap, OSMnx, SciPy"],
  ["Reporting", "ReportLab (PDF), CSV export"],
  ["Quality", "pytest, Git, GitHub"],
], [1600, 3440]));

// IV. Methodology
add(H1("Data and Methods"));
add(H2("Dataset"));
add(body("Openly redistributable hourly speed and volume data for these Indian corridors could not be obtained. A simulated dataset was therefore generated and is labelled as such throughout the application. It covers fifty real corridors, forty in Bengaluru and five each in Mumbai and Delhi, from 1 January 2024 to 30 June 2025, giving 656,400 hourly records. Each corridor has an assumed capacity and free-flow speed. Hourly demand is drawn from a weekday profile with morning and evening peaks, a flatter weekend profile, a reduction on public holidays, a festive-season increase and a small yearly growth. City-specific monsoon months add rainfall, Delhi winter mornings add fog, and about 1.5% of hours carry a random incident. The data pipeline accepts a measured dataset with the same columns, so the simulated records can be replaced without code changes."));
add(H2("Features and Labels"));
add(body("Ten input features are used: city, corridor, hour of day, day of week, month, weekend flag, holiday flag, hourly rainfall, vehicle count and the volume-to-capacity ratio, that is, the vehicle count divided by the corridor’s assumed capacity. The last is the usual measure of loading in traffic engineering [7]. The label is derived from the ratio of observed speed //v// to free-flow speed //v//_{f}:"));
add(EQ("//r// = //v// / //v//_{f}"));
add(body("Hours with //r// ≥ 0.75 are labelled Low, 0.50 ≤ //r// < 0.75 Moderate, 0.30 ≤ //r// < 0.50 High, and //r// < 0.30 Severe. Fig. 4 later shows how strongly the share of congested hours depends on time of day and day type."));
add(H2("Chronological Evaluation"));
add(body("Records are ordered by timestamp and split without shuffling: the first 70% of hours for training, the next 15% for validation and the last 15% for testing. Training therefore ends on 17 January 2025, validation ends on 9 April 2025, and the test period runs to 30 June 2025. This mirrors real use, in which a model trained on the past must predict the future, and prevents information from later hours leaking into training [13]. Fig. 2 summarises the full pipeline."));
add(figure(FIG("fig2_pipeline.png"), "Methodology pipeline from raw hourly records to the deployed model."));
add(H2("Models"));
add(body("Three approaches are compared. The **baseline** predicts the most frequent level seen in training for the same corridor, hour and day type. The **Random Forest** [1] uses 150 trees with a maximum depth of 22 and class weights balanced within each bootstrap sample. **XGBoost** [2] uses 350 trees of depth 7 with a learning rate of 0.08 and row and column subsampling of 0.9. Categorical features are one-hot encoded for the tree ensembles [6]. Because the four classes are imbalanced, the main metric is the macro-averaged F1-score over //K// = 4 classes:"));
add(EQ("macro-F1 = (1 / //K//) Σ_{k} F1_{k}"));
add(body("The model with the best validation macro-F1 is deployed, and all models are then reported on the untouched test period."));
add(H2("Time-Aware Route Planning"));
add(body("The Bengaluru road network is represented as a directed graph whose nodes are intersections and whose edges are road segments, with one-way streets preserved. For a departure hour //h//, each edge receives an estimated speed adapted from the volume-delay idea of [7]:"));
add(EQ("//v//_{e} = //v//_{f,e} / [(1 + (α_{e} //D//(//h//))^{4}) (1 + 0.025 ρ)]"));
add(body("Here //v//_{f,e} is a free-flow speed set by road class, α_{e} is a load factor that is higher for arterial roads, //D//(//h//) is the time-of-day demand profile and ρ is rainfall in millimetres per hour. On major roads within 1.2 km of the forty monitored Bengaluru corridors, the classifier’s predicted class probabilities replace this generic estimate. The cost of edge //e// with length ℓ_{e} is then"));
add(EQ("//c//_{e} = ℓ_{e} / //v//_{e}"));
add(body("Dijkstra’s algorithm is run twice from the origin, once with //c//_{e} to obtain the fastest route and once with ℓ_{e} to obtain the shortest route. Origin and destination are snapped to the nearest intersection with a k-d tree. The same fixed paths are also costed for all 24 departure hours, which yields a best-time-to-leave curve. Fig. 3 shows the workflow."));
add(figure(FIG("fig3_routing.png"), "Route-planning workflow. The fastest route minimises estimated travel time; the shortest route minimises distance."));

// V. Implementation
add(H1("Implementation and Testing"));
add(body("The software was developed in four increments following an iterative, agile process [11]: a minimal Flask prototype, the analytics and prediction modules, the route planner, and finally usability work such as a guided one-time map download. Each increment was demonstrated, reviewed and kept as a separate version in Git. The prediction page also offers a 24-hour outlook that forecasts every hour of a chosen day on a corridor and names the best and worst times to travel. The delivered code is about 3,400 lines; the basic COCOMO organic-mode model [12] estimates an effort of 8.7 person-months for a project of this size, which was considerably reduced in practice by reuse of open-source libraries."));
add(body("Quality was checked at several levels. Unit tests cover label thresholds, the holiday calendar and data preparation. Integration tests cover the prediction API, prediction history, report generation and the route API. A dedicated test asserts that every training timestamp precedes every validation and test timestamp. Routing is tested on a synthetic street grid, where the fastest path must take a longer but faster arterial road at night and travel times must rise at peak hours and in rain. All 29 automated tests pass, and the user interface was additionally checked with browser screenshots at desktop and phone widths."));

// VI. Results
add(H1("Results and Discussion"));
add(H2("Traffic Patterns"));
add(body("Fig. 4 shows the share of hours labelled High or Severe across all corridors. On weekdays the share rises from almost zero before 07:00 to a morning peak at 09:00, falls to a few percent in the early afternoon, and reaches 94% at 19:00. Weekends show only a smaller evening peak of about 26%. During daytime hours, heavy rain of at least 7.6 mm/h lowered average speed from about 31.2 km/h to 23.1 km/h and roughly doubled the share of congested hours, from 27.1% to 51.5%."));
add(figure(FIG("fig4_hourly.png"), "Share of hours labelled High or Severe by hour of day, all fifty corridors, weekdays versus weekends."));
add(H2("Model Comparison"));
add(body("Table II reports test-period results. Both ensembles outperform the baseline by a wide margin. XGBoost achieves the best macro-F1 and accuracy and was selected on validation macro-F1 (0.911 against 0.903 for the Random Forest). The difference between the two ensembles is small, whereas the gain over the baseline is large. Training took about 21 s for the Random Forest and 25 s for XGBoost on a four-core machine. The volume-to-capacity feature matters: without it, the Random Forest reached only 0.846 test macro-F1 on the fifty-corridor data, because it had to infer each corridor’s capacity from its identifier; with it, the score rises to 0.901."));
add(table("Test-Period Performance (98,500 Hourly Records)", ["Model", "Accuracy", "Macro-P", "Macro-R", "Macro-F1"], [
  ["Historical average", "0.809", "0.699", "0.649", "0.665"],
  ["Random Forest", "0.924", "0.896", "0.908", "0.901"],
  ["XGBoost (deployed)", "0.933", "0.921", "0.900", "0.910"],
], [1640, 850, 850, 850, 850]));
add(body("Fig. 5 breaks the scores down by class. The baseline does well on the frequent Low class but poorly on Severe hours, with an F1-score of 0.44, because it cannot react to the actual volume or to rain. Both ensembles exceed 0.85 on every class. For the Random Forest, the volume-to-capacity ratio accounts for 0.55 of the total feature importance, followed by vehicle count (0.21) and hour of day (0.12)."));
add(figure(FIG("fig5_f1.png"), "Per-class F1-scores on the test period for the three models."));
add(body("The normalised confusion matrix of the deployed model in Fig. 6 shows that nearly all errors fall between adjacent levels, for example Moderate hours predicted as Low. Confusion between distant levels, such as Low and Severe, is practically absent, which matters for users because such mistakes would be the most misleading."));
add(figure(FIG("fig6_confusion.png"), "Normalised confusion matrix of the deployed XGBoost model on the test period. Rows sum to one."));

// VII. Challenges
add(H1("Challenges and Solutions"));
add(body("Several practical problems arose during development. Table III summarises them with the solutions adopted; several are general lessons for similar student and research projects."));
add(table("Problems Faced and Solutions Adopted", ["Problem", "Solution"], [
  ["No open hourly traffic data for Indian cities", "Labelled simulated dataset and an import path for measured data"],
  ["Starter code evaluated on a random split", "Chronological split with a leakage test"],
  ["Monthly trend chart silently merged two years", "SQL alias renamed after visual review"],
  ["Styles and charts failed without internet access", "Libraries bundled locally for offline use"],
  ["City road-map download stalled or failed", "Tiled download with retries, mirror servers and a progress bar"],
  ["Library interface changed between versions", "Build pipeline exercised by an offline test"],
  ["Accuracy fell as corridors were added", "Volume-to-capacity feature from traffic engineering"],
], [2360, 2680]));

// VIII. Limitations
add(H1("Limitations and Future Work"));
add(body("The main limitation is the data: scores obtained on simulated records are optimistic and will be lower on measured data, which contains sensor faults, gaps and events that no feature describes. Second, vehicle count is an input, so the classifier estimates current conditions for a given volume rather than forecasting several hours ahead. Third, travel times in the route planner are model estimates and not live traffic. Future work will (i) replace the simulated records with measured data from traffic authorities or commercial providers, (ii) add lagged features or sequence models such as [8] for multi-hour forecasting, (iii) integrate live weather, and (iv) extend route planning to Mumbai and Delhi."));

// IX. Conclusion
add(H1("Conclusion"));
add(body("This paper described NammaRoute, a software-only system that predicts corridor congestion and plans time-aware routes. Under a chronological evaluation, gradient-boosted trees raised macro-F1 from 0.665 for a historical baseline to 0.910, with the largest gain on the rare Severe class. Coupling the classifier with a road-graph router lets users compare the fastest and shortest routes and choose a better departure time. The design keeps every component open source and documented, so the same pipeline can be retrained as soon as measured traffic data becomes available."));

// References
P.push(new Paragraph({ children: [new TextRun({ text: "References", font: FONT, size: 20, smallCaps: true })], alignment: AlignmentType.CENTER, spacing: { before: 200, after: 100 } }));
const refs = [
  "L. Breiman, “Random forests,” //Machine Learning//, vol. 45, no. 1, pp. 5–32, 2001.",
  "T. Chen and C. Guestrin, “XGBoost: A scalable tree boosting system,” in //Proc. 22nd ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining//, 2016, pp. 785–794.",
  "E. W. Dijkstra, “A note on two problems in connexion with graphs,” //Numerische Mathematik//, vol. 1, pp. 269–271, 1959.",
  "G. Boeing, “OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks,” //Computers, Environment and Urban Systems//, vol. 65, pp. 126–139, 2017.",
  "M. Haklay and P. Weber, “OpenStreetMap: User-generated street maps,” //IEEE Pervasive Computing//, vol. 7, no. 4, pp. 12–18, 2008.",
  "F. Pedregosa //et al.//, “Scikit-learn: Machine learning in Python,” //J. Machine Learning Research//, vol. 12, pp. 2825–2830, 2011.",
  "Bureau of Public Roads, //Traffic Assignment Manual//. Washington, DC, USA: U.S. Dept. of Commerce, 1964.",
  "Y. Li, R. Yu, C. Shahabi, and Y. Liu, “Diffusion convolutional recurrent neural network: Data-driven traffic forecasting,” in //Proc. Int. Conf. Learning Representations (ICLR)//, 2018.",
  "Y. Lv, Y. Duan, W. Kang, Z. Li, and F.-Y. Wang, “Traffic flow prediction with big data: A deep learning approach,” //IEEE Trans. Intelligent Transportation Systems//, vol. 16, no. 2, pp. 865–873, 2015.",
  "B. M. Williams and L. A. Hoel, “Modeling and forecasting vehicular traffic flow as a seasonal ARIMA process: Theoretical basis and empirical results,” //J. Transportation Engineering//, vol. 129, no. 6, pp. 664–672, 2003.",
  "R. S. Pressman and B. R. Maxim, //Software Engineering: A Practitioner’s Approach//, 8th ed. New York, NY, USA: McGraw-Hill, 2015.",
  "B. W. Boehm, //Software Engineering Economics//. Englewood Cliffs, NJ, USA: Prentice-Hall, 1981.",
  "C. Bergmeir and J. M. Benítez, “On the use of cross-validation for time series predictor evaluation,” //Information Sciences//, vol. 191, pp. 192–213, 2012.",
  "E. I. Vlahogianni, M. G. Karlaftis, and J. C. Golias, “Short-term traffic forecasting: Where we are and where we’re going,” //Transportation Research Part C//, vol. 43, pp. 3–19, 2014.",
];
refs.forEach((r, i) => P.push(new Paragraph({
  children: [new TextRun({ text: `[${i + 1}]`, font: FONT, size: 16 }), new TextRun({ children: [new Tab()], font: FONT, size: 16 }), ...runs(r, { size: 16 })],
  tabStops: [{ type: TabStopType.LEFT, position: 360 }], indent: { left: 360, hanging: 360 },
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 40 },
})));

// ---------------------------------------------------------------- document
const page = { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1440, left: 900, right: 900 } };
const doc = new Document({
  creator: "NammaRoute project", title: "NammaRoute — IEEE paper",
  styles: { default: { document: { run: { font: FONT, size: 20 } } } },
  sections: [
    { properties: { page }, children: front },
    { properties: { page, type: SectionType.CONTINUOUS, column: { count: 2, space: 360, equalWidth: true } }, children: P.filter((x) => x && typeof x === "object") },
  ],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log("wrote", OUT); });
