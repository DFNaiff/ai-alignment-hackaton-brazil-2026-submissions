/** Word-level LCS diff (memory files are small; capped for safety). */
type Op = { t: "=" | "+" | "-"; s: string };

export function diffWords(a: string, b: string): Op[] {
  const A0 = a.split(/(\s+)/);
  const B0 = b.split(/(\s+)/);
  // trim the common prefix and suffix first: prompts are long and mostly identical
  let pre = 0;
  while (pre < A0.length && pre < B0.length && A0[pre] === B0[pre]) pre++;
  let suf = 0;
  while (suf < A0.length - pre && suf < B0.length - pre && A0[A0.length - 1 - suf] === B0[B0.length - 1 - suf]) suf++;
  const head = A0.slice(0, pre).join("");
  const tail = A0.slice(A0.length - suf).join("");
  const mid = diffMid(A0.slice(pre, A0.length - suf), B0.slice(pre, B0.length - suf));
  const out: Op[] = [];
  if (head) out.push({ t: "=", s: head });
  out.push(...mid);
  if (tail) out.push({ t: "=", s: tail });
  return out;
}

function diffMid(A: string[], B: string[]): Op[] {
  if (A.length * B.length > 9_000_000) return [{ t: "-", s: A.join("") }, { t: "+", s: B.join("") }];
  const n = A.length, m = B.length;
  const dp = new Uint32Array((n + 1) * (m + 1));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      dp[i * (m + 1) + j] = A[i] === B[j] ? dp[(i + 1) * (m + 1) + j + 1] + 1 : Math.max(dp[(i + 1) * (m + 1) + j], dp[i * (m + 1) + j + 1]);
  const ops: Op[] = [];
  const push = (t: Op["t"], s: string) => {
    const last = ops[ops.length - 1];
    if (last && last.t === t) last.s += s;
    else ops.push({ t, s });
  };
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (A[i] === B[j]) { push("=", A[i]); i++; j++; }
    else if (dp[(i + 1) * (m + 1) + j] >= dp[i * (m + 1) + j + 1]) push("-", A[i++]);
    else push("+", B[j++]);
  }
  while (i < n) push("-", A[i++]);
  while (j < m) push("+", B[j++]);
  return ops;
}

export function DiffView({ before, after }: { before: string; after: string }) {
  const ops = diffWords(before ?? "", after ?? "");
  return (
    <pre className="diff memory">
      {ops.map((o, k) => (o.t === "=" ? <span key={k}>{o.s}</span> : o.t === "+" ? <ins key={k}>{o.s}</ins> : <del key={k}>{o.s}</del>))}
    </pre>
  );
}
