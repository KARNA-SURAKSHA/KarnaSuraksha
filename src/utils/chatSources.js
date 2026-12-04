/**
 * Normalize and deduplicate backend RAG source metadata for safe citizen display.
 * Never exposes internal IDs (document_id, chunk_id), distances, or paths.
 */
export function normalizeChatSources(rawSources) {
  if (!Array.isArray(rawSources) || rawSources.length === 0) {
    return [];
  }

  const seen = new Set();
  const normalized = [];

  for (const item of rawSources) {
    if (!item || typeof item !== "object") {
      continue;
    }

    const title =
      typeof item.document_title === "string"
        ? item.document_title.trim()
        : "";
    const topic =
      typeof item.topic_or_category === "string"
        ? item.topic_or_category.trim()
        : "";
    const pageRaw = item.page_reference;
    const hasPage =
      pageRaw !== null &&
      pageRaw !== undefined &&
      pageRaw !== "" &&
      !Number.isNaN(Number(pageRaw));
    const page = hasPage ? Number(pageRaw) : null;

    if (!title && !topic) {
      continue;
    }

    const dedupeKey = `${title.toLowerCase()}|${topic.toLowerCase()}|${page ?? ""}`;
    if (seen.has(dedupeKey)) {
      continue;
    }
    seen.add(dedupeKey);

    normalized.push({
      document_title: title || topic,
      topic_or_category: title && topic ? topic : null,
      page_reference: page,
    });
  }

  return normalized;
}
