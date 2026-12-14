const hostInput = document.getElementById("hostUrl");
const textInput = document.getElementById("reviewText");
const statusEl = document.getElementById("status");

function cleanBaseUrl(raw) {
  return (raw || "http://localhost:8000").trim().replace(/\/+$/, "");
}

chrome.storage?.local?.get(["reviewlens_host"], (res) => {
  if (res && res.reviewlens_host) hostInput.value = res.reviewlens_host;
});

hostInput.addEventListener("change", () => {
  chrome.storage?.local?.set({ reviewlens_host: cleanBaseUrl(hostInput.value) });
});

async function getActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs[0];
}

// Pre-fill selected text from the active tab when opening popup
(async () => {
  try {
    const tab = await getActiveTab();
    if (!tab?.id) return;
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => (window.getSelection ? window.getSelection().toString().trim() : ""),
    });
    if (result) {
      textInput.value = result.slice(0, 4000);
      statusEl.textContent = "Grabbed highlighted text from page.";
    }
  } catch {
    // Restricted browser pages (chrome://) won't allow injection
  }
})();

document.getElementById("btnCheck").addEventListener("click", () => {
  const txt = textInput.value.trim();
  if (!txt) {
    statusEl.textContent = "Highlight or paste a review first.";
    return;
  }
  const base = cleanBaseUrl(hostInput.value);
  chrome.storage?.local?.set({ reviewlens_host: base });
  chrome.tabs.create({ url: `${base}/?check=${encodeURIComponent(txt.slice(0, 4000))}` });
});

document.getElementById("btnBatch").addEventListener("click", async () => {
  try {
    const tab = await getActiveTab();
    if (!tab?.id) return;
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => {
        const selectors = [
          '[data-hook="review-body"]',
          '.review-text-content',
          '.ugc-review-body',
          '[itemprop="reviewBody"]',
          '[class*="review"] p',
        ];
        const seen = new Set();
        const out = [];
        for (const sel of selectors) {
          for (const el of document.querySelectorAll(sel)) {
            const t = (el.innerText || "").replace(/\s+/g, " ").trim();
            if (t.length >= 25 && t.length <= 1200 && !seen.has(t)) {
              seen.add(t);
              out.push(t);
            }
            if (out.length >= 20) break;
          }
          if (out.length >= 20) break;
        }
        return out;
      },
    });
    if (!result || result.length === 0) {
      statusEl.textContent = "No review blocks detected on this page — highlight one instead.";
      return;
    }
    const base = cleanBaseUrl(hostInput.value);
    chrome.storage?.local?.set({ reviewlens_host: base });
    const joined = result.join("\n---\n").slice(0, 6500);
    statusEl.textContent = `Sending ${result.length} reviews to ReviewLens...`;
    chrome.tabs.create({ url: `${base}/?batch=${encodeURIComponent(joined)}` });
  } catch {
    statusEl.textContent = "Cannot inspect this browser page — try highlighting a review.";
  }
});
