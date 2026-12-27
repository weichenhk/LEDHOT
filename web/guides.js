// All calculations stay in memory. No project fields are put in URLs or storage.
(() => {
  "use strict";
  const fmt = value => value.toLocaleString("en-US", {maximumFractionDigits: 6});
  const cash = (cents, currency = "$") => currency + (cents / 100).toLocaleString("en-US", {
    minimumFractionDigits: cents % 100 ? 2 : 0, maximumFractionDigits: 2
  });
  const money = value => Math.round(value * 100);

  function quotes({baseA, extraA, baseB, extraB}) {
    const a = money(baseA) + money(extraA);
    const b = money(baseB) + money(extraB);
    const difference = a === b ? "Equal totals" :
      "Offer " + (a < b ? "A" : "B") + " costs " + cash(Math.abs(a-b)) + " less";
    return [difference, "A total " + cash(a), "B total " + cash(b)];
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
    svg.setAttribute("aria-label", cols + " columns and " + rows + " rows of cabinets");
  }

  function wall({cols, rows, px, py, width, height, budget}, svg) {
    const cabinets = cols * rows, perCabinet = px * py;
    const perPort = Math.floor(budget / perCabinet);
    drawGrid(svg, cols, rows, width, height);
    const metresWide = cols * width / 1000, metresHigh = rows * height / 1000;
    const lines = [
      fmt(cols*px) + " × " + fmt(rows*py) + " px",
      fmt(metresWide) + " × " + fmt(metresHigh) + " m · " + fmt(metresWide * metresHigh) + " m²",
      fmt(cabinets) + " cabinets · " + fmt(cabinets*perCabinet) + " pixels"
    ];
    if (perPort === 0) return lines.concat("One cabinet exceeds this port budget.");
    function ports(total, groupSize) {
      const groups = Math.floor(perPort / groupSize);
      return groups ? fmt(Math.ceil(total / groups)) : "Cannot fit";
    }
    return lines.concat([
      "Max. whole cabinets per port · " + fmt(perPort),
      "Min. ports by cabinet count · " + fmt(Math.ceil(cabinets / perPort)),
      "Min. ports for full rows · " + ports(rows,cols),
      "Min. ports for full columns · " + ports(cols,rows)
    ]);
  }

  function uhdCheck({cols, rows, px, py}) {
    const wide = cols * px, high = rows * py;
    if (wide === 3840 && high === 2160) return "This grid matches UHD exactly at native resolution.";
    const x = Math.ceil(3840 / px), y = Math.ceil(2160 / py);
    const match = x * px === 3840 && y * py === 2160;
    const actual = "Your grid is " + fmt(wide) + " × " + fmt(high) + " px. ";
    return actual + (match ?
      "For an exact native match, use " + x + " columns and " + y + " rows of these cabinets." :
      "These whole cabinets cannot match UHD exactly. Covering the image takes at least " +
      x + " columns and " + y + " rows, giving " + fmt(x * px) + " × " + fmt(y * py) + " px.");
  }

  const tools = {quotes, maintenance, h2, wall};
  for (const panel of document.querySelectorAll("[data-calc]")) {
    const key = panel.dataset.calc;
    const inputs = [...panel.querySelectorAll("input")];
    const selects = [...panel.querySelectorAll("select")];
    const output = panel.querySelector("output");
    const drawing = panel.querySelector("svg");
    const print = panel.querySelector("[data-print]");
    const reset = panel.querySelector("[data-reset]");
    const sample = panel.querySelector("#worked-example");
    const notes = [...panel.querySelectorAll(".quote-notes textarea")];
    const uhd = panel.querySelector(".uhd-fit p");
    const ceilings = key === "h2" && document.querySelector("[data-ceilings]");
    const labelOf = input => input.labels[0].textContent.trim();
    function show(lines) {
      output.replaceChildren(...lines.map((line, i) => {
        const element = document.createElement(i ? "span" : "strong");
        element.textContent = line;
        return element;
      }));
    }
    function update() {
      if (key === "h2") {
        const receiver = panel.querySelector('[name="receiver"]');
        receiver.disabled = panel.querySelector('[name="bits"]').value === "8";
        receiver.closest("label").hidden = receiver.disabled;
        for (const select of selects) {
          select.labels[0].dataset.printValue = select.selectedOptions[0].textContent;
        }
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
        show(quotes(Object.fromEntries(amounts.map(el => [el.dataset.field, Number(el.value)]))));
        print.disabled = false;
        return;
      }
      // A missing quote is pending, not a zero or an error. Malformed numbers
      // can also have an empty value, so check badInput before treating it as blank.
      const missing = key === "quotes" ?
        inputs.filter(el => el.validity.valueMissing && !el.validity.badInput) : [];
      const invalid = inputs.filter(el => !missing.includes(el) &&
        (!el.validity.valid || !Number.isFinite(el.valueAsNumber)));
      for (const input of inputs) {
        input.setAttribute("aria-invalid", String(invalid.includes(input)));
        if (panel.hasAttribute("data-summary")) {
          const number = input.valueAsNumber;
          input.labels[0].dataset.printValue = invalid.includes(input) ? "Invalid" :
            missing.includes(input) ? "Pending" : key === "quotes" ? cash(money(number)) : fmt(number);
        }
      }
      print.disabled = Boolean(invalid.length || missing.length);
      if (drawing) drawing.toggleAttribute("hidden", Boolean(invalid.length));
      if (ceilings) ceilings.hidden = Boolean(invalid.length);
      if (invalid.length) {
        if (uhd) uhd.textContent = "Check the highlighted values before comparing the grid.";
        const field = invalid[0];
        const label = labelOf(field);
        const range = field.min + "–" + fmt(+field.max);
        output.textContent = key === "h2" && cn ? label + "请填写 " + range + " 之间的整数。" :
          key === "maintenance" ?
          label + "请填写 " + range + " 范围内的数字，最多两位小数。" :
          key === "quotes" ? "For " + label + ", enter " + range + " USD with up to two decimal places." :
          label + " requires " + (field.step === "1" ? "a whole number" : "a number with up to two decimals") +
          " in the range " + range + ".";
        return;
      }
      if (missing.length) {
        output.textContent = missing.length === inputs.length ? "Enter all four amounts to compare." :
          "Comparison incomplete. Enter " + new Intl.ListFormat("en").format(missing.map(labelOf)) + ".";
        return;
      }
      const values = Object.fromEntries(inputs.map(el => [el.name, el.valueAsNumber]));
      for (const select of selects) {
        values[select.name] = select.name === "receiver" ? select.value : Number(select.value);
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
      show(tools[key](values, drawing));
    }
    const p2 = key === "wall" && new URLSearchParams(location.search).get("example") === "p2";
    const initial = p2 ? {px:250, py:250} : {};
    function preset(values) {
      for (const field of notes) field.value = "";
      for (const select of selects) {
        select.selectedIndex = Math.max(0, [...select.options].findIndex(opt => opt.defaultSelected));
      }
      for (const input of inputs) input.value = values[input.name] ?? input.defaultValue;
      update();
    }
    panel.addEventListener("input", update);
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
      reset.textContent = p2 ? "Reset to 10 × 6 P2 example" : "Reset to 10 × 6 example";
      panel.querySelector("[data-example]").addEventListener("click", () => preset({cols:11, rows:7}));
    }
    if (panel.hasAttribute("data-summary")) window.addEventListener("beforeprint", update);
    if (p2) preset(initial);
    else update();
    panel.hidden = false;
  }

  // Share a canonical article URL or the published question, never calculator
  // inputs, project notes, URL parameters or a visitor's local file path.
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
      try {
        await navigator.clipboard.writeText(value);
        message.textContent = say("Copied", "已复制");
      } catch {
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
