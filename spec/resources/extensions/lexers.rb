# frozen_string_literal: true
# Colors for FunkTalk as it is typed at a prompt, and for the grammar

require 'rouge'

module Rouge
  module Lexers
    class Funk < RegexLexer
      title     'FunkTalk'
      tag       'funk'
      filenames '*.funk'

      state :root do
        # what was typed begins with > or . and the rest is the answer
        rule %r/^[>.] /, Generic::Prompt, :code
        rule %r/.+/, Generic::Output
        rule %r/\n/, Text
      end

      state :code do
        rule %r/\n/, Text, :pop!
        rule %r/[ \t]+/, Text::Whitespace
        rule %r/#.*/, Comment::Single
        rule %r/@(?:\w+|"[^"\n]*")/, Str::Symbol
        rule %r/"(?:[^"\\\n]|\\.)*"|'[^'\n]*'/, Str::Double
        rule %r/\d[\w]*(?:\.\d+(?:e[+-]?\d+)?)?/, Num
        rule %r/(?<!\.)\b(?:and|or|xor|not|is|in|return|class|include|self|Self|super|true|false|nil)\b/, Keyword
        rule %r/[A-Z]\w*/, Name::Class
        rule %r/\w+(?==?:\s*\{)/, Name::Function
        rule %r/\w+/, Name
        rule %r/\|>|!>|->|<-|[-+*\/%^<>=!?&$]+|\.\./, Operator
        rule %r/./, Punctuation
      end
    end

    class EBNF < RegexLexer
      title 'EBNF'
      tag   'ebnf'

      state :root do
        rule %r/\s+/, Text::Whitespace
        rule %r/"[^"\n]*"|'[^'\n]*'/, Str::Double
        rule %r/\?[^?\n]*\?/, Comment
        rule %r/^\w+/, Name::Class
        rule %r/\w+/, Name
        rule %r/[^\w\s]/, Operator
      end
    end
  end
end
