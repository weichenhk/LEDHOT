// All calculations stay in memory. No project fields are put in URLs or storage.
(() => {
  "use strict";
  const fmt = value => value.toLocaleString("en-US", {maximumFractionDigits: 6});
  const cash = (cents, currency = "$") => currency + (cents / 100).toLocaleString("en-US", {
    minimumFractionDigits: cents % 100 ? 2 : 0, maximumFractionDigits: 2
  });
  const money = value => Math.round(value * 100);

  function quotes({baseA, extraA, baseB, extraB, area, currency}) {
    const a = money(baseA) + money(extraA);
    const b = money(baseB) + money(extraB);
    const price = cents => cash(cents, currency === "CNY" ? "¥" : "$");
    const lower = a < b ? "A" : "B", gap = price(Math.abs(a-b));
    const difference = a === b ? say("Equal totals", "两家合计相同") :
      say("Offer " + lower + " costs " + gap + " less", lower + " 便宜 " + gap);
    const lines = [difference, say("A total ", "A 合计 ") + price(a), say("B total ", "B 合计 ") + price(b)];
    if (area) {
      // area is supplied in m², with up to three decimals. Round each rate independently.
      const milliArea = Math.round(area*1000);
      const rate = (amount, unit) => (amount*1000*unit/milliArea/100).toLocaleString("en-US",
        {minimumFractionDigits:2, maximumFractionDigits:2});
      for (const [unit, factor] of [["m²", 1], ["ft²", 0.3048 ** 2]]) {
        lines.push(currency + "/" + unit + " · A " + rate(a,factor) + " · B " + rate(b,factor));
      }
    }
    return lines;
  }

  function maintenance({initial, restock, recovery, service}) {
    const spent = money(initial) + money(restock);
    const basisPoints = Math.round(recovery * 100);
    const residual = Math.round(money(initial) * basisPoints / 10000);
    return [
      "预计总成本 " + cash(spent - residual + money(service), "¥"),
      "采购支出 " + cash(spent, "¥") + "   ·   期末可收回 " + cash(residual, "¥"),
      "本期材料成本 " + cash(spent - residual, "¥") + "   ·   其他成本 " + cash(money(service), "¥")
    ];
  }

  const cn = document.documentElement.lang.startsWith("zh");
  const say = (english, chinese) => cn ? chinese : english;

  // NovaStar H2 Specifications V1.18.0, PDF pp. 10, 36–37.
  // Enhanced cards only. Ports 5–8 can never count as independent outputs.
  function h2({width, height, cabW, cabH, cards, bits, receiver}) {
    const target = width * height, ports = cards * 4;
    const result = [fmt(target) + say(" pixels · ", " 像素 · ") + ports + say(" primary ports", " 个主用光口")];
    const exact = width % cabW === 0 && height % cabH === 0;
    const cabinets = (width / cabW) * (height / cabH);
    if (!exact) {
      result.push(say("The cabinet grid does not match the wall exactly. Check the pixel sizes. Only pixel ceilings are shown.",
        "箱体无法整除整屏点阵，请核对像素尺寸。以下只比较像素总量。"));
    } else {
      result.push(fmt(width/cabW) + " × " + fmt(height/cabH) + " = " + fmt(cabinets) + say(" cabinets", " 箱"));
    }
    function check(type, limit) {
      const available = ports * limit;
      const perPort = Math.floor(limit / (cabW * cabH));
      const portUnit = n => n === 1 ? " port" : " ports";
      const lower = Math.ceil(target / limit);
      const whole = perPort ? Math.ceil(cabinets / perPort) : Infinity;
      const delta = target > available ?
        say(fmt(target-available) + " pixels short", "总量差 " + fmt(target-available) + " 像素") :
        say("Pixel count within ceiling", "总量未超上限");
      result.push(type + " · " + fmt(limit) + " × " + ports + " = " + fmt(available) + " · " + delta);
      if (!exact) return;
      if (!perPort) {
        result.push(say("One whole cabinet exceeds the port limit.", "一个整箱已超过单口上限。"));
        return;
      }
      const math = say("Pixel minimum " + lower + " · " + fmt(perPort) + " cabinets/port · Whole-cabinet minimum " + fmt(whole),
        "按总量至少 " + lower + " 口 · 每口最多 " + fmt(perPort) + " 箱 · 按整箱至少 " + fmt(whole) + " 口");
      result.push(math + (whole > ports ?
        say(" · Short by " + fmt(whole-ports) + portUnit(whole-ports), " · 还差 " + fmt(whole-ports) + " 口") :
        say(" · Verify routing", " · 还须核对走线")));
    }
    if (bits === 8) check("8 bit", 6500000);
    else {
      if (receiver !== "specified") check(say("10-bit common", "10 bit 普通"), 3250000);
      if (receiver !== "common") check(say("10-bit specified", "10 bit 指定"), 4800000);
      if (receiver === "unknown") result.push(say("Receiver unconfirmed. Ask for model-specific evidence before using 4.8 M.",
        "接收卡型号待核。采用 480 万上限前，先取得对应型号的依据。"));
    }
    result.push(say("Lower bounds only. Verify frame rate, signal path and backup mode.",
      "以上仅为口数下限。请复核帧率、下游链路和主备模式。"));
    return result;
  }

  function drawGrid(svg, cols, rows, width, height) {
    const scale = Math.min(300 / (width * cols), 180 / (height * rows));
    const w = width * scale, h = height * scale;
    const set = (selector, attributes) => {
      const node = svg.querySelector(selector);
      for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    };
    const x = (300 - w * cols) / 2, y = (180 - h * rows) / 2;
    // Position the tile pattern at the screen's own origin. This also avoids
    // creating thousands of DOM nodes for large displays.
    set(".layout", {x: 0, y: 0, width: w * cols, height: h * rows,
                    transform: "translate(" + x + " " + y + ")"});
    set("#tiles", {width:w, height:h});
    const gap = Math.min(2, w/5, h/5);
    set(".tile", {width:w-gap, height:h-gap, x:gap/2, y:gap/2, rx:gap/2});
    svg.setAttribute("aria-label", say(cols + " columns and " + rows + " rows of cabinets",
      "箱体排布 " + cols + " 列 " + rows + " 行"));
  }

  function gridForSize(values) {
    if (values.layout === "grid") return "";
    // Work in hundredths of a millimetre so exact boundaries stay exact.
    const round = values.layout === "fit" ? Math.floor : Math.ceil;
    const count = (metres, mm) => round(Math.round(metres*100000) / Math.round(mm*100));
    values.cols = count(values.targetW, values.width);
    values.rows = count(values.targetH, values.height);
    if (!values.cols || !values.rows) return say(
      "One cabinet will not fit inside this space. Check its width and height.",
      "目标范围放不下一个完整箱体，请核对宽高。");
    if (values.cols > 500 || values.rows > 500) return say(
      "This grid exceeds the calculator limit of 500 columns or rows.",
      "排布超过试算范围，行数和列数各自最多 500。");
    return "";
  }

  function wall({cols, rows, px, py, width, height, budget, layout, targetW, targetH}, svg) {
    const cabinets = cols * rows, perCabinet = px * py;
    const perPort = Math.floor(budget / perCabinet);
    drawGrid(svg, cols, rows, width, height);
    const metresWide = cols * width / 1000, metresHigh = rows * height / 1000;
    const gcd = (a,b) => b ? gcd(b,a%b) : a;
    const common = gcd(cols*px, rows*py);
    const lines = [
      fmt(cols*px) + " × " + fmt(rows*py) + " px",
      say("Canvas ratio ", "画布宽高比 ") + (cols*px/common) + "∶" + (rows*py/common),
      fmt(metresWide) + " × " + fmt(metresHigh) + " m · " + fmt(metresWide * metresHigh) + " m²",
      cols + " × " + rows + " = " + fmt(cabinets) + say(" cabinets · ", " 箱 · ") +
        fmt(cabinets*perCabinet) + say(" pixels", " 像素")
    ];
    if (layout !== "grid") {
      const gap = (target, actual) => Math.abs(Math.round(100000*(target-actual)))/100;
      const dx = gap(targetW,metresWide), dy = gap(targetH,metresHigh);
      const label = layout === "fit" ? say("Unused", "剩余") : say("Over target", "超出");
      lines.push(dx || dy ? label + say(" width ", " 宽 ") + fmt(dx) + " mm" +
        say(" · height ", " · 高 ") + fmt(dy) + " mm" : say("Exact size match", "尺寸恰好吻合"));
    }
    if (!cn) lines.push([metresWide,metresHigh].map(m => (m / 0.3048).toFixed(2)).join(" × ") + " ft");
    if (perPort === 0) return lines.concat(say("One cabinet exceeds this port budget.", "单个箱体已超过网口预算。"));
    function ports(total, groupSize) {
      const groups = Math.floor(perPort / groupSize);
      return groups ? fmt(Math.ceil(total / groups)) : say("Cannot fit", "单口放不下");
    }
    const minimum = Math.ceil(cabinets / perPort);
    return lines.concat([
      say("Max. whole cabinets per port · ", "每口最多整箱数 · ") + fmt(perPort),
      say("Min. ports by cabinet count · ", "按整箱最少网口 · ") + fmt(minimum),
      say("By count with 1∶1 backup · ≥ ", "按整箱加一对一备份 · 至少 ") + fmt(2*minimum) + say(" ports", " 口"),
      say("Min. ports for full rows · ", "整行走线最少网口 · ") + ports(rows,cols),
      say("Min. ports for full columns · ", "整列走线最少网口 · ") + ports(cols,rows)
    ]);
  }

  function uhdCheck({cols, rows, px, py}) {
    const wide = cols * px, high = rows * py;
    if (wide === 3840 && high === 2160) return say("This grid matches UHD exactly at native resolution.",
      "当前点阵刚好为 3,840 × 2,160，可按原生分辨率匹配 UHD。");
    const x = Math.ceil(3840 / px), y = Math.ceil(2160 / py);
    const match = x * px === 3840 && y * py === 2160;
    if (cn) return "当前为 " + fmt(wide) + " × " + fmt(high) + " 像素。" + (match ?
      "用这种箱体排 " + x + " 列 " + y + " 行就能恰好匹配 UHD。" :
      "整箱拼接无法恰好匹配 UHD。至少排 " + x + " 列 " + y + " 行才能容纳画面，得到 " +
      fmt(x*px) + " × " + fmt(y*py) + " 像素。");
    const actual = "Your grid is " + fmt(wide) + " × " + fmt(high) + " px. ";
    return actual + (match ?
      "For an exact native match, use " + x + " columns and " + y + " rows of these cabinets." :
      "These whole cabinets cannot match UHD exactly. Covering the image takes at least " +
      x + " columns and " + y + " rows, giving " + fmt(x * px) + " × " + fmt(y * py) + " px.");
  }

  // Only explicitly previewed numeric results can be exported. Never read
  // notes, query strings or page text when preparing the supplier request.
  function supplierBrief(v, lines) {
    const rule = v.layout === "grid" ? "Use the cabinet grid below." :
      (v.layout === "fit" ? "Fit inside " : "Cover at least ") + fmt(v.targetW) + " × " + fmt(v.targetH) + " m.";
    return [
      "LED wall quotation request",
      rule,
      "Cabinet · " + fmt(v.width) + " × " + fmt(v.height) + " mm · " + fmt(v.px) + " × " + fmt(v.py) + " px",
      "Assumed budget · " + fmt(v.budget) + " pixels per active port",
      "",
      "Proposed layout and theoretical limits",
      ...lines,
      "",
      "Please confirm the active dimensions, full controller and receiver models, frame rate and bit depth.",
      "Provide a port map with loads and backup routing. Check all limits before confirming feasibility.",
      "Itemize installation, freight, commissioning and spares. State exclusions and warranty terms."
    ].join("\n");
  }

  function quoteGap(box, inputs, missing, currency) {
    if (missing.some(field => !field.name.startsWith("extra"))) return;
    const amount = Object.fromEntries(inputs.map(field => [field.name, money(field.valueAsNumber)]));
    const side = missing[0].name.slice(-1);
    const other = side === "A" ? "B" : "A";
    const both = missing.length === 2;
    let heading = "Both offers have unconfirmed extras";
    let context = "Ask both suppliers for the same scope before comparing totals.";
    if (!both) {
      const gap = amount["base" + other] + amount["extra" + other] - amount["base" + side];
      const cost = cash(Math.abs(gap), currency === "CNY" ? "¥" : "$");
      heading = gap < 0 ? "Offer " + side + " is already " + cost + " above " + other :
        "Offer " + side + " breaks even at " + cost + " in extras";
      context = gap < 0 ? "Even zero extras would leave this offer above the other total." :
        gap === 0 ? "Only a confirmed zero charge would tie the offers." :
        "Below that amount, " + side + " costs less. Above it, " + other + " costs less.";
      context += " Confirm matching scope and currency first.";
    }
    box.querySelector("[data-threshold]").textContent = heading;
    box.querySelector("[data-context]").textContent = context;
    box.querySelector("[data-ask]").textContent = both ? "Ask both suppliers" : "Ask supplier " + side;
    box.querySelector("#supplier-question").textContent =
      "Please itemize all charges outside your base price, including installation, commissioning, freight and taxes. Which items are included or excluded, and what is the total extra cost?";
    box.hidden = false;
  }

  const tools = {quotes, maintenance, h2, wall};
  for (const panel of document.querySelectorAll("[data-calc]")) {
    const key = panel.dataset.calc;
    const allInputs = [...panel.querySelectorAll("input")];
    const selects = [...panel.querySelectorAll("select")];
    const output = panel.querySelector("output");
    const brief = panel.querySelector("[data-brief]");
    const gap = panel.querySelector("[data-break-even]");
    const briefText = panel.querySelector("#supplier-brief");
    if (brief) brief.querySelector("[data-download-brief]").addEventListener("click", () => {
      if (brief.hidden || !briefText.textContent) return;
      const file = new Blob(["\uFEFF", briefText.textContent, "\n"], {type:"text/plain;charset=utf-8"});
      const link = document.createElement("a");
      link.href = URL.createObjectURL(file);
      link.download = "led-wall-brief.txt";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    const drawing = panel.querySelector("svg");
    const print = panel.querySelector("[data-print]");
    const reset = panel.querySelector("[data-reset]");
    const sample = panel.querySelector("#worked-example");
    const notes = [...panel.querySelectorAll(".quote-notes textarea")];
    const uhd = panel.querySelector(".uhd-fit p");
    const ceilings = key === "h2" && document.querySelector("[data-ceilings]");
    const layout = panel.querySelector('[name="layout"]');
    const budgetNote = panel.querySelector("[data-budget-note]");
    const currency = panel.querySelector('[name="currency"]');
    const labelOf = input => input.labels[0].textContent.trim();
    function show(lines) {
      output.replaceChildren(...lines.map((line, i) => {
        const element = document.createElement(i ? "span" : "strong");
        element.textContent = line;
        return element;
      }));
    }
    function update() {
      const handoff = brief || gap;
      if (handoff) {
        handoff.hidden = true;
        const feedback = handoff.querySelector(".copy-result");
        if (feedback) feedback.replaceChildren();
        if (brief) briefText.textContent = "";
      }
      if (layout) {
        for (const field of allInputs) {
          const bySize = layout.value !== "grid";
          const inactive = (bySize ? ["cols","rows"] : ["targetW","targetH"]).includes(field.name);
          field.disabled = inactive;
          field.labels[0].hidden = inactive;
        }
      }
      const inputs = allInputs.filter(el => !el.disabled);
      if (budgetNote) {
        const budget = panel.querySelector('[name="budget"]').valueAsNumber;
        budgetNote.textContent = budget === 659722 ?
          say("659,722 px · MX40 Pro V1.5.0 example, A10s Pro, 8-bit at 60 Hz, port width ≥ 128 px.",
            "659,722 像素 · MX40 Pro V1.5.0 算例，A10s Pro、8 bit、60 Hz，单口带载宽度至少 128 像素。") :
          budget === 650000 ? say("650,000 px · VX400 Quick Configuration example, port 1.",
            "650,000 像素 · VX400 快速配屏算例中的网口 1。") : "";
        budgetNote.hidden = !budgetNote.textContent;
      }
      if (key === "h2") {
        const receiver = panel.querySelector('[name="receiver"]');
        receiver.disabled = panel.querySelector('[name="bits"]').value === "8";
        receiver.closest("label").hidden = receiver.disabled;
      }
      for (const select of selects) {
        select.labels[0].dataset.printValue = select.selectedOptions[0].textContent;
      }
      if (notes.length) {
        const printed = notes.filter(n => n.value.trim()).map(n => {
          const line = document.createElement("p");
          line.textContent = n.labels[0].textContent.trim() + " · " + n.value.trim();
          return line;
        });
        panel.querySelector("[data-notes-print]").replaceChildren(...printed);
      }
      if (sample && !sample.hidden) {
        const amounts = [...sample.querySelectorAll("data")];
        const sampleAmounts = Object.fromEntries(amounts.map(el => [el.dataset.field, Number(el.value)]));
        show(quotes({...sampleAmounts, area:15, currency:"USD"}));
        print.disabled = false;
        return;
      }
      // A missing quote is pending, not a zero or an error. Malformed numbers
      // can also have an empty value, so check badInput before treating it as blank.
      const missing = key === "quotes" ?
        inputs.filter(el => el.validity.valueMissing && !el.validity.badInput) : [];
      const blank = el => !el.required && !el.value && !el.validity.badInput;
      const invalid = inputs.filter(el => !missing.includes(el) && !blank(el) &&
        (!el.validity.valid || !Number.isFinite(el.valueAsNumber)));
      for (const input of inputs) {
        input.setAttribute("aria-invalid", String(invalid.includes(input)));
        if (panel.hasAttribute("data-summary")) {
          const number = input.valueAsNumber;
          input.labels[0].dataset.printValue = invalid.includes(input) ? say("Invalid", "输入有误") :
            missing.includes(input) ? say("Pending", "待填") : blank(input) ? "—" :
            key === "quotes" && input.name !== "area" ? cash(money(number), currency.value === "CNY" ? "¥" : "$") : fmt(number);
        }
      }
      print.disabled = Boolean(invalid.length || missing.length);
      if (drawing) drawing.toggleAttribute("hidden", Boolean(invalid.length));
      if (ceilings) ceilings.hidden = Boolean(invalid.length);
      if (invalid.length) {
        if (uhd) uhd.textContent = say("Check the highlighted values before comparing the grid.", "请先检查标出的输入项。");
        const field = invalid[0];
        const label = labelOf(field);
        const range = field.min + "–" + fmt(+field.max);
        const integer = field.step === "1", precision = field.step === "0.001" ? 3 : 2;
        const unit = currency && field.name !== "area" ? " " + currency.value : "";
        output.textContent = cn ? label + "请填写 " + range + unit +
          (integer ? " 范围内的整数。" : " 范围内的数字，最多" + (precision === 3 ? "三" : "两") + "位小数。") :
          label + " requires " + (integer ? "a whole number" : "a number with up to " + precision + " decimals") +
          " in the range " + range + unit + ".";
        return;
      }
      if (missing.length) {
        if (gap) quoteGap(gap, inputs, missing, currency.value);
        output.textContent = missing.length === inputs.filter(el => el.required).length ?
          say("Enter all four amounts to compare.", "填齐四项金额后即可比较。") :
          say("Comparison incomplete. Enter " + new Intl.ListFormat("en").format(missing.map(labelOf)) + ".",
            "还需填写" + missing.map(labelOf).join("、") + "。");
        return;
      }
      const values = Object.fromEntries(inputs.map(el => [el.name, el.valueAsNumber]));
      for (const select of selects) {
        values[select.name] = ["bits","cards"].includes(select.name) ? Number(select.value) : select.value;
      }
      if (layout) {
        const error = gridForSize(values);
        if (error) {
          drawing.setAttribute("hidden", "");
          print.disabled = true;
          output.textContent = error;
          uhd.textContent = say("Check the wall size first.", "请先核对屏幕尺寸。");
          return;
        }
      }
      if (ceilings) {
        const wall = values.width * values.height;
        for (const item of ceilings.querySelectorAll("[data-limit]")) {
          const diff = Number(item.dataset.limit) - wall;
          if (diff === 0) item.textContent = say("At the published maximum", "等于整机上限");
          else if (diff < 0) item.textContent = say(fmt(-diff) + " pixels short", "差 " + fmt(-diff) + " 像素");
          else item.textContent = say(fmt(diff) + " pixels below ceiling", "低于上限 " + fmt(diff) + " 像素");
        }
      }
      if (uhd) uhd.textContent = uhdCheck(values);
      const lines = tools[key](values, drawing);
      show(lines);
      if (brief && values.budget >= values.px * values.py) {
        briefText.textContent = supplierBrief(values, lines);
        brief.hidden = false;
      }
    }
    const example = key === "wall" && new URLSearchParams(location.search).get("example");
    const initial = example === "p2" ? {px:250, py:250} : example === "mx40" ?
      {cols:18, rows:10, px:192, py:192, budget:659722} : {};
    function preset(values) {
      for (const field of notes) field.value = "";
      for (const select of selects) {
        select.selectedIndex = Math.max(0, [...select.options].findIndex(opt => opt.defaultSelected));
      }
      for (const input of allInputs) input.value = values[input.name] ?? input.defaultValue;
      update();
    }
    panel.addEventListener("input", event => {
      if (event.target.matches("input, select, .quote-notes textarea")) update();
    });
    for (const select of selects) select.addEventListener("change", update);
    reset.addEventListener("click", () => preset(initial));
    print.addEventListener("click", () => window.print());
    if (sample) {
      const buttons = panel.querySelectorAll(".quote-views button");
      for (const button of buttons) {
        button.addEventListener("click", () => {
          for (const other of buttons) {
            other.setAttribute("aria-pressed", String(other === button));
            document.getElementById(other.getAttribute("aria-controls")).hidden = other !== button;
          }
          reset.hidden = !sample.hidden;
          update();
        });
      }
    }
    if (key === "wall") {
      reset.textContent = example === "mx40" ? say("Reset to 180 cabinets","恢复 180 箱算例") :
        example === "p2" ? say("Reset to 10 × 6 P2 example","恢复 10 × 6 P2 算例") :
        say("Reset to 10 × 6 example","恢复 10 × 6 算例");
      panel.querySelector("[data-example]").addEventListener("click", () => preset({cols:11, rows:7}));
    }
    if (panel.hasAttribute("data-summary")) window.addEventListener("beforeprint", update);
    if (example === "p2" || example === "mx40") preset(initial);
    else update();
    panel.hidden = false;
  }

  // Article links never include calculator inputs, notes or arbitrary parameters.
  // The separate brief button copies only the text visible in its preview.
  // Allow only the published section ids on both sides of a translation.
  const fragments = new Set([...document.querySelectorAll(".jump-list a")].map(link => link.hash));
  const section = () => fragments.has(location.hash) ? location.hash : "";
  const translationLinks = document.querySelectorAll("[data-translation]");
  function syncLinks() {
    for (const link of translationLinks) link.hash = section();
  }
  syncLinks();
  window.addEventListener("hashchange", syncLinks);
  for (const button of document.querySelectorAll("[data-copy-url], [data-copy-text], [data-copy-feed]")) {
    const message = document.createElement("span");
    message.setAttribute("role", "status");
    message.className = "copy-result";
    button.after(message);
    button.hidden = false;
    button.addEventListener("click", async () => {
      const value = button.dataset.copyUrl ? button.dataset.copyUrl + section() :
        button.dataset.copyFeed || document.getElementById(button.dataset.copyText).textContent.trim();
      const stillCurrent = () => !button.closest("[hidden]") && (!button.dataset.copyText ||
        document.getElementById(button.dataset.copyText).textContent.trim() === value);
      try {
        await navigator.clipboard.writeText(value);
        if (!stillCurrent()) return;
        message.textContent = say("Copied", "已复制");
      } catch {
        if (!stillCurrent()) return;
        const manual = document.createElement("textarea");
        manual.value = value;
        manual.readOnly = true;
        manual.setAttribute("aria-label", say("Copy manually", "请手动复制"));
        message.replaceChildren(say("Select and copy", "请手动复制"), manual);
        manual.focus();
        manual.select();
      }
    });
  }

  document.querySelector('a[href="#editorial"]')?.addEventListener("click", () => {
    document.getElementById("editorial").open = true;
  });

  const sheet = document.querySelector(".check-sheet");
  if (sheet) {
    const boxes = [...sheet.querySelectorAll("input")];
    const status = sheet.querySelector("output");
    const showCount = () => {
      const marked = boxes.filter(box => box.checked).length;
      status.textContent = marked + " / " + boxes.length + say(" checked", " 项已勾选");
    };
    sheet.addEventListener("change", showCount);
    sheet.querySelector("[data-sheet-reset]").addEventListener("click", () => {
      for (const box of boxes) box.checked = false;
      showCount();
    });
    sheet.querySelector("[data-sheet-print]").addEventListener("click", () => window.print());
    sheet.querySelector(".check-controls").hidden = false;
    showCount();
  }

  const filters = document.querySelector(".segments");
  if (filters) {
    for (const button of filters.querySelectorAll("[data-filter]")) {
      button.addEventListener("click", () => {
        for (const other of filters.querySelectorAll("[data-filter]")) {
          other.setAttribute("aria-pressed",String(other === button));
        }
        const kind = button.dataset.filter;
        for (const row of document.querySelectorAll("[data-kind]")) {
          row.hidden = kind !== "all" && row.dataset.kind !== kind;
        }
      });
    }
    filters.hidden = false;
  }
})();
