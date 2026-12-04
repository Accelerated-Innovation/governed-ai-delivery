# A comment before anything else.
@feature-tag
@second-feature-tag
Feature: Requirements index identity fixture

  Free description text under the feature.

  Background:
    Given the index is empty

  # A comment between the background and the first scenario.
  @mvp
  @scenario:outline-outside-rules
  Scenario Outline: An outline outside any rule
    Given a package named "<name>"
    And the payload
      """json
      {"Given": "inside a doc string", "# not": "a comment"}
      """
    # A comment inside the steps.
    When it is ingested with
      | key  | value |
      | mode | full  |
    Then it is indexed

    @examples-tag
    Examples:
      | name  |
      | alpha |
      | beta  |

  @rule:baseline-is-whole
  Rule: A baseline is whole

    @functional @scenario:baseline-ingested-whole
    Scenario: A baseline tag is ingested as one unit
      Given a baseline tag
      When it is ingested
      Then every package is indexed

  Rule: Digests are computed

    Scenario: Ingest once
      Given a baseline tag
      When it is ingested twice
      Then nothing changes
