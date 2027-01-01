/* Readers can write without an account. The text stays in the box until it has arrived. */
"use strict";
{
  const box = document.querySelector(".feedback[data-inbox]");
  if (box) {
    box.querySelector("template").replaceWith(box.querySelector("template").content);
    const fields = [...box.querySelectorAll("textarea, input")];
    const button = box.querySelector("button"), status = box.querySelector("[role=status]");
    button.addEventListener("click", async () => {
      if (!fields[0].value.trim()) {
        status.textContent = status.dataset.empty;
        fields[0].focus();
        return;
      }
      button.disabled = true;
      status.textContent = status.dataset.wait;
      const body = JSON.stringify({page: box.dataset.page + location.search.slice(0, 120), ...Object.fromEntries(fields.map(f => [f.name, f.value]))});
      let sent = false;
      try {
        sent = (await fetch(box.dataset.inbox, {method: "POST", body, signal: AbortSignal.timeout(20000)})).ok;
      } catch {}
      button.disabled = false;
      status.textContent = sent ? status.dataset.sent : status.dataset.failed;
      if (sent) for (const field of fields) field.value = "";
    });
  }
}
