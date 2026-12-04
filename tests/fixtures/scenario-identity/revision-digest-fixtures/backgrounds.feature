Feature: Backgrounds at both levels

  Background:
    Given the index is empty
    And a repository named "acme/specs"

  Scenario: Outside any rule
    When the baseline is ingested
    Then one package is indexed

  @rule:own-background
  Rule: A rule with its own background

    Background: Rule setup
      Given a held baseline

    @scenario:under-both
    Scenario: Under both backgrounds
      When it is ingested again
      Then nothing changes

  Rule: A rule with none

    Scenario: Under the feature background only
      When a later tag is ingested
      Then the earlier one is superseded
