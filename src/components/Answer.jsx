const INLINE_MARKDOWN =
  /(`+)(.+?)\1|\[([^\]]+)\]\((https?:\/\/[^\s)]+|mailto:[^\s)]+)\)|\*\*([^*]+)\*\*|__([^_]+)__|\*([^*\n]+)\*|_([^_\n]+)_/g;

function inline(text) {
  const nodes = [];
  let cursor = 0;

  for (const match of text.matchAll(INLINE_MARKDOWN)) {
    const [token, ticks, code, linkText, href, boldA, boldB, italicA, italicB] =
      match;
    const index = match.index;

    if (index > cursor) nodes.push(text.slice(cursor, index));
    if (ticks) {
      nodes.push(<code key={index}>{code}</code>);
    } else if (linkText) {
      nodes.push(
        <a key={index} href={href} target="_blank" rel="noreferrer">
          {linkText}
        </a>,
      );
    } else if (boldA || boldB) {
      nodes.push(<strong key={index}>{boldA || boldB}</strong>);
    } else {
      nodes.push(<em key={index}>{italicA || italicB}</em>);
    }

    cursor = index + token.length;
  }

  if (cursor < text.length) nodes.push(text.slice(cursor));
  return nodes;
}

export default function Answer({ text }) {
  const lines = String(text ?? "").replace(/\r\n?/g, "\n").split("\n");
  const blocks = [];
  let index = 0;

  const isBlockStart = (line) =>
    /^\s*```/.test(line) ||
    /^\s{0,3}#{1,6}\s+/.test(line) ||
    /^\s{0,3}(?:[-*+•]\s+|\d+[.)]\s+)/.test(line) ||
    /^\s{0,3}>/.test(line) ||
    /^\s{0,3}(?:[-*_]\s*){3,}$/.test(line);

  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index += 1;
      continue;
    }

    const fence = line.match(/^\s*```([\w.+-]*)\s*$/);
    if (fence) {
      const codeLines = [];
      index += 1;
      while (index < lines.length && !/^\s*```\s*$/.test(lines[index])) {
        codeLines.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) index += 1;
      blocks.push({
        type: "code",
        language: fence[1],
        text: codeLines.join("\n"),
      });
      continue;
    }

    const heading = line.match(/^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (heading) {
      blocks.push({
        type: "heading",
        level: Math.min(heading[1].length, 4),
        text: heading[2],
      });
      index += 1;
      continue;
    }

    if (/^\s{0,3}(?:[-*_]\s*){3,}$/.test(line)) {
      blocks.push({ type: "rule" });
      index += 1;
      continue;
    }

    const listItem = line.match(/^(\s{0,6})([-*+•]|(\d+)[.)])\s+(.*)$/);
    if (listItem) {
      const ordered = Boolean(listItem[3]);
      const items = [];
      while (index < lines.length) {
        const item = lines[index].match(
          /^(\s{0,6})([-*+•]|(\d+)[.)])\s+(.*)$/,
        );
        if (!item || Boolean(item[3]) !== ordered) break;
        items.push({ depth: Math.floor(item[1].length / 2), text: item[4] });
        index += 1;
      }
      blocks.push({ type: "list", ordered, items });
      continue;
    }

    const quote = line.match(/^\s{0,3}>\s?(.*)$/);
    if (quote) {
      const quoteLines = [];
      while (index < lines.length) {
        const quotedLine = lines[index].match(/^\s{0,3}>\s?(.*)$/);
        if (!quotedLine) break;
        quoteLines.push(quotedLine[1]);
        index += 1;
      }
      blocks.push({ type: "quote", text: quoteLines.join(" ") });
      continue;
    }

    const paragraphLine = (value) => ({
      text: value.replace(/(?: {2,}|\\)$/, "").trim(),
      hardBreak: /(?: {2,}|\\)$/.test(value),
    });
    const paragraph = [paragraphLine(line)];
    index += 1;
    while (
      index < lines.length &&
      lines[index].trim() &&
      !isBlockStart(lines[index])
    ) {
      paragraph.push(paragraphLine(lines[index]));
      index += 1;
    }
    blocks.push({ type: "paragraph", lines: paragraph });
  }

  return (
    <div className="term-answer">
      {blocks.map((block, i) => {
        if (block.type === "heading") {
          const Tag = `h${block.level}`;
          return (
            <Tag key={i} className="term-heading">
              {inline(block.text)}
            </Tag>
          );
        }
        if (block.type === "code") {
          return (
            <div className="term-code-wrap" key={i}>
              <div className="term-code-header">
                <span>{block.language || "CODE"}</span>
              </div>
              <pre className="term-code" tabIndex={0}>
                <code>{block.text}</code>
              </pre>
            </div>
          );
        }
        if (block.type === "list") {
          const Tag = block.ordered ? "ol" : "ul";
          return (
            <Tag className="term-list" key={i}>
              {block.items.map((item, itemIndex) => (
                <li
                  key={itemIndex}
                  style={{ "--list-depth": Math.min(item.depth, 3) }}
                >
                  {inline(item.text)}
                </li>
              ))}
            </Tag>
          );
        }
        if (block.type === "quote") {
          return (
            <blockquote className="term-quote" key={i}>
              {inline(block.text)}
            </blockquote>
          );
        }
        if (block.type === "rule") return <hr className="term-rule" key={i} />;

        return (
          <p className="term-paragraph" key={i}>
            {block.lines.map((paragraphLine, lineIndex) => (
              <span key={lineIndex}>
                {lineIndex > 0 && " "}
                {inline(paragraphLine.text)}
                {paragraphLine.hardBreak && <br />}
              </span>
            ))}
          </p>
        );
      })}
    </div>
  );
}

