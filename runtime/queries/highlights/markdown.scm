
(atx_heading
  (atx_h1_marker) @punctuation.definition.heading.markdown
  (inline) @heading.1.markdown)

(atx_heading
  (atx_h2_marker) @punctuation.definition.heading.markdown
  (inline) @heading.2.markdown)

(atx_heading
  (atx_h3_marker) @punctuation.definition.heading.markdown
  (inline) @heading.3.markdown)

(atx_heading
  (atx_h4_marker) @punctuation.definition.heading.markdown
  (inline) @heading.4.markdown)

(atx_heading
  (atx_h5_marker) @punctuation.definition.heading.markdown
  (inline) @heading.5.markdown)

(atx_heading
  (atx_h6_marker) @punctuation.definition.heading.markdown
  (inline) @heading.6.markdown)

(setext_heading
  (paragraph) @markup.heading.setext.1.markdown
  (setext_h1_underline) @punctuation.definition.heading.markdown)

(setext_heading
  (paragraph) @markup.heading.setext.2.markdown
  (setext_h2_underline) @punctuation.definition.heading.markdown)

[
  (list_marker_plus)
  (list_marker_minus)
  (list_marker_star)
  (list_marker_dot)
  (list_marker_parenthesis)
] @punctuation.definition.list.begin.markdown

[
  (list_marker_dot)
  (list_marker_parenthesis)
] @constant.numeric.list.markdown

[
  (task_list_marker_checked)
  (task_list_marker_unchecked)
] @punctuation.definition.task.markdown

(task_list_marker_checked) @markup.list.checked.markdown

[
  (indented_code_block)
  (fenced_code_block)
] @markup.raw.block.markdown

(fenced_code_block_delimiter) @punctuation.definition.raw.markdown

(link_destination) @markup.underline.link.markdown
(link_label) @constant.other.reference.link.markdown
(thematic_break) @meta.separator.markdown

[
  (block_continuation)
  (block_quote_marker)
] @punctuation.definition.quote.begin.markdown

(backslash_escape) @escape
