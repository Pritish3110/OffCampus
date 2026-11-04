const CATEGORY_STYLES = {
  "Easy Apply": "border border-emerald-500/30 bg-emerald-500/15 text-emerald-500",
  "Manual Apply": "border border-orange-500/30 bg-orange-500/15 text-orange-500"
};

export default function CategoryBadge({ category }) {
  return (
    <span
      className={`inline-flex min-h-[28px] items-center rounded-full px-3 py-1 text-xs font-semibold tracking-[0.01em] ${
        CATEGORY_STYLES[category] || CATEGORY_STYLES["Manual Apply"]
      }`}
    >
      {category}
    </span>
  );
}
