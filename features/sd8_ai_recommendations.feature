# SD-8: Personalized & AI Recommendations - Manual Requests

Feature: AI movie and show recommendations (User Story SD-8)
  As a logged-in user
  I want to enter a free-text prompt and receive AI-generated recommendations
  So that I can get highly specific suggestions

  Background:
    Given I am logged into my account
    And I am on the AI Recommendations page

  Scenario: Scenario: Submit a recommendation prompt to the AI service
    When I enter the request "I want to watch a comedy"
    And I submit my recommendation request
    Then I should see a list of recommended movies or shows
    And my prompt should be sent to the AI service

  Scenario: Submit an empty recommendation request
    When I submit my recommendation request without entering text
    Then I should see a message asking me to enter a request
    And no recommendation should be submitted

  Scenario: Receive recommendations with recommendation counts
    Given I am logged into my account
    And I am on the AI Recommendations page
    When I enter the request "feel-good sci-fi like The Martian"
    And I submit my recommendation request
    Then I should see recommended titles
    And the response should include recommendation counts