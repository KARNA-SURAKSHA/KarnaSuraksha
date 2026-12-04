# KarnaSuraksha RAG — Step 7E: Frontend Source Attribution Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Scope:** Frontend source attribution only (no backend, ChromaDB, or `SYSTEM_PROMPT` changes)

---

## 1. Files Inspected

- `src/api.js` (`api.medicalChat`, lines 473–489) — confirmed it returns the parsed `/medical-chat` JSON payload directly; no changes needed.
- `src/components/MedicalChatbot.jsx` — full-page citizen chatbot (`messages` state, `MedicalMarkdown` card renderer).
- `src/pages/user/dashboard/DashboardChatbot.jsx` — compact dashboard sidebar chatbot (`latestAssistant` + `FormattedResponse` renderer).
- `package.json` & `src/**/*.css` — confirmed Tailwind CSS utility styling (`vite build` + `eslint`).

---

## 2. Files Created & Modified

| File | Action | Purpose |
|---|---|---|
| `src/utils/chatSources.js` | **Created** | `normalizeChatSources(rawSources)` helper that validates, deduplicates, and strips internal fields (`document_id`, `chunk_id`, `distance`, paths) and missing values |
| `src/components/MedicalChatSources.jsx` | **Created** | Compact, responsive `<MedicalChatSources sources={...} compact={...} />` component displaying **Sources used** with `document_title`, optional `Topic:` and `Page:` |
| `src/components/MedicalChatbot.jsx` | **Modified** | Stores `sources: normalizeChatSources(response?.sources)` on each assistant message and renders `<MedicalChatSources sources={message.sources} />` beneath `<MedicalMarkdown />` |
| `src/pages/user/dashboard/DashboardChatbot.jsx` | **Modified** | Stores `sources: normalizeChatSources(response?.sources)` on assistant messages and renders `<MedicalChatSources sources={latestAssistant.sources} compact />` beneath `<FormattedResponse />` |

---

## 3. Implementation & Backward Compatibility Details

- **No internal metadata exposed:** `normalizeChatSources()` keeps only `document_title`, `topic_or_category`, and `page_reference` (omitting `document_id`, `chunk_id`, `distance`, and filesystem paths).
- **Missing & legacy handling:** Missing `sources` (`undefined` / `null`), empty `sources: []`, or API error fallback messages render `null` (no empty box, no `undefined`/`null` text).
- **Deduplication:** Deduplicates by `(document_title, topic_or_category, page_reference)`.
- **Per-message binding:** Each assistant message in `messages` stores its own `sources` array, keeping citations tied to the right turn in multi-turn conversations.
- **Responsive design:** Uses `flex-wrap`, `break-words`, and compact/standard sizing variants (`compact` in `DashboardChatbot`, standard in `MedicalChatbot`).

---

## 4. Test Cases, Lint & Build Results

### Unit & Logic Checks (`normalizeChatSources`, Node ESM) — **7 / 7 Passed**
1. **Single source:** Renders title, topic, and page; strips `document_id`. — **Passed**
2. **Multiple sources & deduplication:** Duplicate entries collapsed cleanly; `chunk_id` and `distance` stripped. — **Passed**
3. **Missing optional metadata:** `topic_or_category: null` / `page_reference: undefined` normalized to `null` (not rendered). — **Passed**
4. **Empty `sources: []`:** Returns `[]` (component renders `null`). — **Passed**
5. **Legacy response without `sources`:** `undefined` / `null` returns `[]` without error. — **Passed**
6. **Multi-turn conversation messages:** Separate assistant messages retain independent `sources` arrays. — **Passed**
7. **API error fallback:** Error messages have `sources: []` and render normally. — **Passed**

### Build & Lint Verification
- **`npm run build` (`vite build`):** **Passed** (`4,439` modules transformed, built in `5.14s`, exit code `0`).
- **`npx eslint src/utils/chatSources.js src/components/MedicalChatSources.jsx src/pages/user/dashboard/DashboardChatbot.jsx`:** **Passed** (`0` errors, `0` warnings). *(Note: `MedicalChatbot.jsx` has 2 pre-existing unused-variable lint errors on lines `4` and `308` unrelated to this change.)*

---

## 5. Known Limitations

- **Desktop & mobile layout:** Responsive wrapping (`flex-wrap`, `break-words`) and compact sizing are implemented in Tailwind CSS and verified via production build; live browser screenshot rendering was not captured in this CLI-only verification pass.
- **Backend untouched:** No backend files, `SYSTEM_PROMPT`, ChromaDB, embeddings, or chunks were modified.
