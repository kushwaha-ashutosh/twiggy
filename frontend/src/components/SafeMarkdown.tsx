import type { ReactNode } from "react";

function inline(text: string, keyPrefix: string): ReactNode[] {
  const pieces = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).filter(Boolean);
  return pieces.map((piece, index) => {
    const key = `${keyPrefix}-${index}`;
    if (piece.startsWith("**") && piece.endsWith("**")) return <strong key={key}>{piece.slice(2, -2)}</strong>;
    if (piece.startsWith("`") && piece.endsWith("`")) return <code key={key}>{piece.slice(1, -1)}</code>;
    return <span key={key}>{piece}</span>;
  });
}

function cells(line: string) {
  return line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
}

export function SafeMarkdown({ content }: { content: string }) {
  const lines = content.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let index = 0;
  while (index < lines.length) {
    const line = lines[index].trim();
    if (!line) { index += 1; continue; }
    if (line.startsWith("|") && index + 1 < lines.length && /^\|?\s*:?-{2,}/.test(lines[index + 1].trim())) {
      const header = cells(line);
      index += 2;
      const rows: string[][] = [];
      while (index < lines.length && lines[index].includes("|")) { rows.push(cells(lines[index])); index += 1; }
      blocks.push(<div className="markdown-table-wrap" key={`table-${index}`}><table><thead><tr>{header.map((cell) => <th key={cell}>{inline(cell, `th-${index}`)}</th>)}</tr></thead><tbody>{rows.map((row, rowIndex) => <tr key={rowIndex}>{row.map((cell, cellIndex) => <td key={`${rowIndex}-${cellIndex}`}>{inline(cell, `td-${index}-${rowIndex}`)}</td>)}</tr>)}</tbody></table></div>);
      continue;
    }
    const heading = line.match(/^#{1,3}\s+(.+)/);
    if (heading) { blocks.push(<h3 key={`heading-${index}`}>{inline(heading[1], `heading-${index}`)}</h3>); index += 1; continue; }
    const listMatch = line.match(/^([-*]|\d+\.)\s+(.+)/);
    if (listMatch) {
      const ordered = /\d+\./.test(listMatch[1]);
      const list: string[] = [];
      while (index < lines.length) {
        const match = lines[index].trim().match(/^([-*]|\d+\.)\s+(.+)/);
        if (!match || (ordered !== /\d+\./.test(match[1]))) break;
        list.push(match[2]); index += 1;
      }
      const List = ordered ? "ol" : "ul";
      blocks.push(<List key={`list-${index}`}>{list.map((item, itemIndex) => <li key={itemIndex}>{inline(item, `li-${index}-${itemIndex}`)}</li>)}</List>);
      continue;
    }
    blocks.push(<p key={`paragraph-${index}`}>{inline(line, `p-${index}`)}</p>);
    index += 1;
  }
  return <div className="safe-markdown">{blocks}</div>;
}
