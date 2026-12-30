(() => {
  if (!window.HTMLDialogElement) return;
  const en = document.documentElement.lang.startsWith("en");
  const normalize = s => s.normalize("NFKC").toLowerCase().replace(/[\s\p{P}]+/gu, "");
  function eligible(el) {
    return el instanceof HTMLSelectElement && !el.multiple && el.size <= 1 && !el.matches(":disabled");
  }
  function open(select, seed = "") {
    const dialog = document.createElement("dialog");
    dialog.className = "option-picker";
    const title = select.getAttribute("aria-label") || select.labels?.[0]?.querySelector("span")?.textContent || select.selectedOptions[0]?.label || (en?"Select":"请选择");
    dialog.setAttribute("aria-label", title);
    dialog.innerHTML = '<header><strong></strong><button type="button">×</button></header><input type="search" autocomplete="off" role="combobox" aria-expanded="true" aria-controls="picker-list"><div id="picker-list" role="listbox"></div>';
    const [head, input, list] = dialog.children;
    head.firstChild.textContent = title;
    const close = head.lastChild;
    close.setAttribute("aria-label", en?"Close":"关闭");
    close.onclick = () => dialog.close();
    input.placeholder = en?"Search options":"输入关键词搜索";
    input.setAttribute("aria-label", input.placeholder);
    input.value = seed;
    const options = Array.from(select.options).filter(o => !o.hidden && !o.matches(":disabled")).map(o => ({
      option:o, key:normalize(o.label+" "+(o.dataset.search || ""))
    }));
    let matches, active;
    function highlight(i) {
      list.children[active]?.classList.remove("active");
      active = i;
      const row = list.children[i];
      if (!matches.length || !row) return input.removeAttribute("aria-activedescendant");
      row.classList.add("active");
      input.setAttribute("aria-activedescendant", row.id);
      row.scrollIntoView({block:"nearest"});
    }
    function choose(i) {
      const o = matches[i]?.option;
      if (!o) return;
      dialog.close();
      if (o.selected) return;
      select.selectedIndex = o.index;
      for (const type of ["input","change"]) select.dispatchEvent(new Event(type,{bubbles:true}));
    }
    function render() {
      const terms = input.value.split(/\s+/).map(normalize).filter(Boolean);
      matches = options.filter(({key}) => terms.every(t => key.includes(t)));
      list.replaceChildren();
      matches.forEach(({option},i) => {
        const row = document.createElement("div");
        row.id = "picker-row-"+i;
        row.setAttribute("role","option");
        row.setAttribute("aria-selected", String(option.selected));
        row.textContent = option.label;
        row.onclick = () => choose(i);
        list.append(row);
      });
      if (!matches.length) list.textContent = en?"No matching options":"没有匹配项，试试更短的关键词";
      list.scrollTop = 0;
      highlight(terms.length?0:Math.max(0,matches.findIndex(m => m.option.selected)));
    }
    input.oninput = render;
    dialog.onkeydown = e => {
      e.stopPropagation();
      if (e.isComposing) return;
      if (e.key==="Escape") {
        e.preventDefault();
        dialog.close();
        return;
      }
      if (["ArrowDown","ArrowUp"].includes(e.key)) {
        e.preventDefault();
        highlight(Math.max(0,Math.min(matches.length-1,active+(e.key==="ArrowDown"?1:-1))));
      } else if (e.key==="Enter" && e.target===input) {
        e.preventDefault();
        choose(active);
      }
    };
    dialog.onclick = e => {
      const r = dialog.getBoundingClientRect();
      if (e.target===dialog && (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom)) dialog.close();
    };
    dialog.onclose = () => dialog.remove();
    document.body.append(dialog);
    (matchMedia("(pointer:coarse)").matches && !seed ? close : input).autofocus = true;
    dialog.showModal();
    render();
  }
  document.addEventListener("mousedown", e => {
    if (eligible(e.target) && e.button===0) {
      e.preventDefault();
      e.target.focus({preventScroll:true});
    }
  });
  document.addEventListener("click", e => {
    if (eligible(e.target)) {
      e.preventDefault();
      open(e.target);
    }
  });
  document.addEventListener("keydown", e => {
    if (!eligible(e.target) || e.ctrlKey || e.metaKey || e.isComposing) return;
    const trigger = ["Enter"," ","ArrowDown","ArrowUp","F4"].includes(e.key);
    if (trigger || e.key.length===1) {
      e.preventDefault();
      open(e.target,trigger?"":e.key);
    }
  });
})();
