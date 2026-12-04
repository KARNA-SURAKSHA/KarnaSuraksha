import { BookOpen } from "lucide-react";
import { normalizeChatSources } from "../utils/chatSources";

/**
 * Compact, responsive source-attribution block rendered beneath assistant answers.
 */
export default function MedicalChatSources({ sources, compact = false }) {
  const items = normalizeChatSources(sources);
  if (items.length === 0) {
    return null;
  }

  return (
    <div
      className={
        compact
          ? "mt-[8px] rounded-[6px] border border-[#DCE5DF] bg-white px-[8px] py-[6px]"
          : "mt-[10px] rounded-[9px] border border-[#DCE5DF] bg-[#F7FAF8] px-[12px] py-[9px]"
      }
      aria-label="Sources used"
    >
      <div
        className={
          compact
            ? "mb-[4px] flex items-center gap-[4px] text-[8.5px] font-semibold uppercase tracking-[0.03em] text-[#347044]"
            : "mb-[5px] flex items-center gap-[5px] text-[11px] font-semibold uppercase tracking-[0.03em] text-[#347044]"
        }
      >
        <BookOpen size={compact ? 10 : 12} strokeWidth={2} />
        <span>Sources used</span>
      </div>

      <ul className={compact ? "space-y-[3px]" : "space-y-[4px]"}>
        {items.map((src, idx) => (
          <li
            key={`${src.document_title}-${src.page_reference ?? "na"}-${idx}`}
            className={
              compact
                ? "text-[8.5px] leading-[1.35] text-[#2F3B34]"
                : "text-[11.5px] leading-[1.45] text-[#2F3B34]"
            }
          >
            <span className="font-medium text-[#18261E] break-words">
              {src.document_title}
            </span>

            {(src.topic_or_category || src.page_reference !== null) && (
              <div
                className={
                  compact
                    ? "mt-[1px] flex flex-wrap gap-x-[8px] text-[8px] text-[#5B6B61]"
                    : "mt-[1px] flex flex-wrap gap-x-[10px] text-[10.5px] text-[#5B6B61]"
                }
              >
                {src.topic_or_category && (
                  <span>Topic: {src.topic_or_category}</span>
                )}
                {src.page_reference !== null && (
                  <span>Page: {src.page_reference}</span>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
