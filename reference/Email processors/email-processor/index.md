---
title: Email processor
excerpt: >-
  Create and manage email processors. For a step-by-step guide, see [Getting
  started with email extraction](doc:getting-started-email).


  An email processor defines how Sensible extracts data from emails sent to a
  dedicated Sensible email address. Each processor specifies the document types
  to extract from the email body and attachments, and the webhooks that receive
  extraction results. When you send an email to the processor's address,
  Sensible automatically runs extraction and delivers results to your webhooks.


  **Email address format**


  Each processor has a production address and a development address.


  | Environment | Address format |

  |---|---|

  | Production | `{processor_name}.{account_alias}@{domain}` |

  | Development | `development.{processor_name}.{account_alias}@{domain}` |


  Find a processor's email addresses by clicking the processor in the **Email
  processors** tab of the Sensible app.


  The development address is generated automatically for every processor.
  Sensible extracts emails sent to the development address using configurations
  published to the `development` environment, not production.


  To receive development extraction results at a separate webhook, add an
  `EnvironmentWebhook` with `"environment": "development"` as the second element
  of the `webhooks` array.
hidden: false
---