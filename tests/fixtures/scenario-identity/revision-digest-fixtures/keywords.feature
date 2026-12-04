Feature: Every scenario keyword and both table keywords

  @scenario:plain-scenario
  Scenario: A plain scenario
    Given a baseline tag

  @scenario:plain-example
  Example: A plain example
    Given a baseline tag

  @scenario:outline-with-examples
  Scenario Outline: An outline with Examples
    Given a package named "<name>"

    Examples:
      | name  |
      | alpha |

  @scenario:template-with-scenarios
  Scenario Template: A template with Scenarios
    Given a package named "<name>"

    Scenarios:
      | name |
      | beta |
