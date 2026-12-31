# Changelog

## Version 2.2.0 - Enhancement release - 2026-12-31

- Added supported Python versions: 3.13, 3.14
- Updated scipy, scikit-learn and glum packages
- Pinned NumPy below 2 for Python 3.10 compatibility

## [Version 2.1.3] - Bugfix Release - 2026-11

* Fix crash when the project contains an ML task without a target variable

## [Version 2.1.2] - Bugfix Release - 2026-07

* Exclude unneeded files from the packaged plugin archive

## [Version 2.1.1] - Bugfix Release - 2026-04

* Fix the statsmodels version for python 3.10

## [Version 2.1.0] - New Feature Release - 2026-03

* Added spline definition support for numerical variables
* Added categorical grouping support for categorical variables
* Added sample weight and offset handling, and improved exposure handling
* Improved validation and persistent error handling in model training configuration
* Improved one-way, lift chart, and variable level stats behavior and fixes

## [Version 2.0.3] - Patch Release - 2026-01

* Bugfix on binary classification

## [Version 2.0.2] - Patch Release - 2026-01

* Ability for non Admin to run the webapp
* Size reduction of the compiled css
* Bugfixes

## [Version 2.0.1] - Patch Release - 2025-11

* Small UI improvements
* Bugfix on explicit Train/Test
* Performance improvement

## [Version 2.0.0] - New Feature Release - 2025-10

* Visual Webapp to train GLMs and assess their fit
* Removal of the custom Model View
* Interactions added to the GLM in the Visual ML

## [Version 1.1.1] - Bugfix Release - 2024-02

* Update the PredictionModelHandler interface

## [Version 1.1.0] - Upgrade Release - 2024-01

* Switched the GLM library from statsmodels to glum

## [Version 1.0.2] - Bugfix Release - 2022-07

* Fixed binary classification prediction output format to fit v11 stricter format

## [Version 1.0.1] - Bugfix Release - 2022-04

* Fixed package requirement dependency issue with python 3.7 for the custom view

## [Version 1.0.0] - Initial Release - 2022-03

* GLM regression in the Visual ML
* GLM binary classification in the Visual ML
* Elastic Net Penalization
* Sample Weighting
* Multi Offset and Exposure Support
* Spline Regression as a recipe
* Spline Regression as a prepare step
* GLM Analysis View including metrics and Actual vs Predicted graphs in Analysis and Saved Models
