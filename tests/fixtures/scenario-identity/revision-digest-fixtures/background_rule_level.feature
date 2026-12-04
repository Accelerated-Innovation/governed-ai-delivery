Feature: A Background inside one Rule

  @scenario:before-any-rule
  Scenario: Before any rule
    Given a baseline tag

  @rule:own-background
  Rule: A rule with its own background

    Background:
      Given a held baseline

    @scenario:under-the-rules-background
    Scenario: Under the rule's background
      When it is ingested again
      Then nothing changes

  Rule: A rule with none

    @scenario:under-no-background
    Scenario: Under no background
      When a later tag is ingested
      Then the earlier one is superseded
