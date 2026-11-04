import { useEffect, useState } from "react";

function parseTags(value) {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function TagInput({ value, onChange, placeholder = "Add a skill and press Enter" }) {
  const [draft, setDraft] = useState("");
  const [tags, setTags] = useState(() => parseTags(value || ""));

  useEffect(() => {
    setTags(parseTags(value || ""));
  }, [value]);

  const updateTags = (nextTags) => {
    setTags(nextTags);
    onChange(nextTags.join(", "));
  };

  const addDraftTag = () => {
    const nextValue = draft.trim();
    if (!nextValue) {
      return;
    }
    if (tags.includes(nextValue)) {
      setDraft("");
      return;
    }
    updateTags([...tags, nextValue]);
    setDraft("");
  };

  const removeTag = (tag) => {
    updateTags(tags.filter((item) => item !== tag));
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addDraftTag();
    }
    if (event.key === "Backspace" && !draft && tags.length > 0) {
      removeTag(tags[tags.length - 1]);
    }
  };

  return (
    <div className="input-shell min-h-[52px] p-3">
      <div className="flex flex-wrap items-center gap-2">
        {tags.map((tag) => (
          <button
            key={tag}
            type="button"
            onClick={() => removeTag(tag)}
            className="tag-pill"
          >
            {tag}
            <span aria-hidden="true">&times;</span>
          </button>
        ))}
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={addDraftTag}
          onKeyDown={handleKeyDown}
          className="min-w-[180px] flex-1 border-0 bg-transparent p-0 text-sm outline-none"
          placeholder={tags.length === 0 ? placeholder : "Add another skill"}
        />
      </div>
    </div>
  );
}
