-- Pandoc filter: inline code -> \texttt{...} (listings' \lstinline breaks on UTF-8 inside macro arguments).
-- A line break is allowed after "_" and "/" so long identifiers and paths fit in narrow table cells.
local map = {
  ["\\"] = "\\textbackslash{}", ["{"] = "\\{", ["}"] = "\\}", ["$"] = "\\$", ["&"] = "\\&",
  ["#"] = "\\#", ["%"] = "\\%", ["_"] = "\\_\\allowbreak{}", ["^"] = "\\^{}", ["~"] = "\\textasciitilde{}",
  ["/"] = "/\\allowbreak{}",
}

function Code(el)
  if not FORMAT:match("latex") then return nil end
  local escaped = el.text:gsub("[\\{}%$&#%%_%^~/]", map)
  return pandoc.RawInline("latex", "\\texttt{" .. escaped .. "}")
end
