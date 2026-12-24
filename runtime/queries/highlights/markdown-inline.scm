
(emphasis) @markup.italic.markdown
(strong_emphasis) @markup.bold.markdown
(code_span) @markup.inline.raw.markdown
(emphasis_delimiter) @punctuation.definition.emphasis.markdown
(code_span_delimiter) @punctuation.definition.raw.markdown

[
  (link_text)
  (link_destination)
  (link_label)
  (uri_autolink)
  (email_autolink)
] @markup.underline.link.markdown

(inline_link ["[" "]" "(" ")"] @punctuation.definition.link.markdown)
(full_reference_link ["[" "]"] @punctuation.definition.link.markdown)
(collapsed_reference_link ["[" "]"] @punctuation.definition.link.markdown)
(shortcut_link ["[" "]"] @punctuation.definition.link.markdown)
(link_label ["[" "]"] @punctuation.definition.link.markdown)
(link_destination ["<" ">"] @punctuation.definition.link.markdown)
(image ["!" "[" "]" "(" ")"] @punctuation.definition.link.markdown)
