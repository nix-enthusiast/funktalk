# -*- coding: utf-8 -*- #
# frozen_string_literal: true
# The colors of code. After the default style of Pygments,
# https://github.com/pygments/pygments/blob/master/pygments/styles/default.py

require 'rouge'

module Rouge
  module Themes
    class FunkTalk < CSSTheme
      name 'funktalk'

      extend HasModes

      def self.make_light!
        palette :comment    => '#3D7B7B'
        palette :keyword    => '#8d1638'
        palette :string     => '#1f6f5c'
        palette :function   => '#5b3fa8'
        palette :variable   => '#19177C'
        palette :number     => '#8a5a1f'
        palette :operator   => '#666666'
        palette :type       => '#5b3fa8'
        palette :bgDefault  => '#f8f8f8'
        palette :fgDefault  => '#000000'
      end

      mode! :light

      style Text,                     :fg => :fgDefault, :bg => :bgDefault
      style Text::Whitespace,         :fg => '#bbbbbb'
      
      style Keyword,                  :fg => :keyword, :bold => true
      style Keyword::Pseudo,          :bold => false
      style Keyword::Type,            :fg => :type,    :bold => false
      style Operator::Word,           :fg => '#8d1638', :bold => true

      style Comment,                  :fg => :comment, :italic => true
      style Comment::Preproc,         :fg => '#9C6500', :italic => false

      style Name::Function,           :fg => :function
      style Name::Class,              :fg => :function, :bold => true
      style Name::Namespace,          :fg => :function, :bold => true
      style Name::Builtin,            :fg => :keyword
      style Name::Variable,           :fg => :variable
      style Name::Constant,           :fg => '#880000'
      style Name::Attribute,          :fg => '#687822'
      style Name::Tag,                :fg => :keyword, :bold => true

      style Str,                      :fg => :string
      style Str::Doc,                 :italic => true
      style Str::Interpol,            :fg => '#A45A77', :bold => true
      style Str::Escape,              :fg => '#AA5D1F', :bold => true
      style Num,                      :fg => :number
      
      style Operator,                 :fg => :operator

      style Generic::Heading,         :fg => '#8d1638', :bold => true
      style Generic::Prompt,          :fg => '#8d1638', :bold => true
      style Generic::Output,          :fg => '#555555'
      style Generic::Error,           :fg => '#E40000'
      style Error,                    :fg => '#FF0000', :border => '#FF0000'
    end
  end
end
