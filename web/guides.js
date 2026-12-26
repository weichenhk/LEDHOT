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
    return [difference, "A total " + cash(a) + "   ·   B total " + cash(b)];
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

  function h2({width, height}) {
    const target = width * height;
    const cards = [["H_16xRJ45+2xfiber",20800000],["H_20xRJ45",26000000],["H_4xfiber",41600000]];
    return [fmt(target) + " pixels", ...cards.map(([name, limit]) => {
      if (target === limit) return name + " · At the published maximum";
      const label = target > limit ? " short" : " headroom";
      return name + " · " + fmt(Math.abs(limit - target)) + " pixels" + label;
    })];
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

  const tools = {quotes, maintenance, h2, wall};
  for (const panel of document.querySelectorAll("[data-calc]")) {
    const key = panel.dataset.calc;
    const inputs = [...panel.querySelectorAll("input")];
    const output = panel.querySelector("output");
    const drawing = panel.querySelector("svg");
    const print = panel.querySelector("[data-print]");
    function update() {
      const invalid = inputs.find(el => !el.validity.valid || !Number.isFinite(el.valueAsNumber));
      for (const input of inputs) input.setAttribute("aria-invalid", String(!input.validity.valid));
      print.disabled = Boolean(invalid);
      if (drawing) drawing.toggleAttribute("hidden", Boolean(invalid));
      if (invalid) {
        const label = invalid.labels[0].textContent.trim();
        const range = invalid.min + "–" + fmt(+invalid.max);
        output.textContent = key === "maintenance" ?
          label + "请填写 " + range + " 范围内的数字，最多两位小数。" :
          label + " requires " + (invalid.step === "1" ? "a whole number" : "a number with up to two decimals") +
          " in the range " + range + ".";
        return;
      }
      const values = Object.fromEntries(inputs.map(el => [el.name, el.valueAsNumber]));
      const lines = tools[key](values, drawing);
      output.replaceChildren(...lines.map((line, i) => {
        const element = document.createElement(i ? "span" : "strong");
        element.textContent = line;
        return element;
      }));
    }
    const example = panel.querySelector("[data-example]");
    function preset(values = {}) {
      for (const input of inputs) input.value = values[input.name] ?? input.defaultValue;
      update();
    }
    panel.addEventListener("input", update);
    panel.querySelector("[data-reset]").addEventListener("click", () => preset());
    print.addEventListener("click", () => window.print());
    if (example) example.addEventListener("click", () => preset({cols:11, rows:7}));
    if (key === "wall" && new URLSearchParams(location.search).get("example") === "p2") {
      preset({px:250, py:250});
    } else {
      update();
    }
    panel.hidden = false;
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
