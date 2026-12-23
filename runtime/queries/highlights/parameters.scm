
(formal_parameters
  (pattern/identifier) @variable.parameter)

(formal_parameters
  (pattern/array_pattern
    (identifier) @variable.parameter))

(formal_parameters
  (pattern/object_pattern
    [
      (pair_pattern value: (identifier) @variable.parameter)
      (shorthand_property_identifier_pattern) @variable.parameter
    ]))
