---
title: Multi-document extractions
excerpt: >-
  Split a PDF containing multiple documents, such as a loan package, and extract
  each document's data separately using LLM or fingerprint segmentation.
deprecated: false
hidden: false
metadata:
  title: ''
  description: >-
    Split a PDF containing multiple documents, such as a loan package, and
    extract each document's data separately using LLM or fingerprint
    segmentation.
  robots: index
next:
  description: ''
---
Sensible supports extracting multiple documents from a single file (a "portfolio"). For example, for a portfolio file containing two invoices, a 1040 tax document, and a contract, Sensible can segment each document by its page range in the file, and return its extracted data separately.

Sensible recommends extracting each document in a portfolio using its own document type, so you can write [validations](doc:validate-extractions) for each type. For example, use an "income tax" doc type and an "invoice" doc type for the portfolio file in the previous example, rather than creating a "combined_tax_and_invoice" doc type.

To segment the subdocuments in a portfolio file,  you have the following options:

|                     | LLM-based                                                                                                                                                                                           | Text-based ("fingerprints")                                                                                                                   |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Segmentation method | Sensible prompts an LLM to segment the documents based on user-provided descriptions of the documents and their contents. For more information, see [Document type descriptions](doc:descriptions). | Sensible finds user-configured text matches ("fingerprints") to segment documents. For more information, see [fingerprints](doc:fingerprint). |
| Granularity         | at the document type level                                                                                                                                                                          | at the config level                                                                                                                           |

Other tradeoffs between LLM and layout-based methods apply. For more tradeoffs, see [Choosing an extraction approach](doc:author).

### Limitations

- For a list of supported portfolio file types, see [Supported file types](doc:file-types).
- Sensible doesn't support segmenting a document that start mid-page in a portfolio. It expects that the first page of each document in a portfolio starts at the top of a page.

## Extracting from a portfolio

To extract from a portfolio, take the following steps:

1. Enable segmentation with one of the following alternatives:

- **LLM mode**: In the document type's **Settings** tab, describe the document type in the **Description** field. For examples of descriptions, see [LLM example](doc:portfolio#llm-example) and [Document type descriptions](doc:descriptions). If a document type has more than one config, see [Fingerprints in LLM mode](doc:portfolio#fingerprints-in-llm-mode).
- **Fingerprint mode**: Ensure every config in each of the portfolio's document types has a [fingerprint](doc:fingerprint#portfolios). Fingerprints test for text matches on first pages, last pages, and other page types. For an example of fingerprints, see [Fingerprint example](doc:portfolio#fingerprint-example). In the portfolio extraction response's `errors` array, Sensible lists each document type that has no fingerprints, and if it finds no documents, each config that has no fingerprints. To extract the pages that no fingerprint matches, see [Fallback document type for unidentified document segments in a portfolio](doc:portfolio#fallback-document-type-for-unidentified-document-segments-in-a-portfolio).

2. Create an extraction request with one of the following alternatives:

- **Sensible app**:

  - On the **Extract** tab, upload the portfolio file.
  - Click the **Portfolio** button and specify either **fingerprint mode** or **LLM mode**.
  - Select the document types contained in the portfolio file.
  - Click **Extract**.
- **API or SDK**:

  - In a portfolio extraction API endpoint, specify the segmentation method and doc types, for example:

    ```json
    curl --location 'https://api.sensible.so/v0/extract_from_url?environment=production&document_name=portfolio_bank_paystub_tax' \
    --header 'Content-Type: application/json' \
    --header 'Authorization: ••••••' \
    --data '{
        "document_url":"https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_bank_paystub_tax.pdf",
        "types": [
              "bank_statements",
              "pay_stubs",
              "1040s"
              
         ],
         "segment_documents_with": "llm"
         
    }'
    ```

    For information about extracting from portfolios using the SDKs, see the [SDK documentation](doc:sdk-guides).

The extraction response includes document extractions and their page ranges in the portfolio.

### Fallback document type for unidentified document segments in a portfolio

If a portfolio contains documents that none of your document types recognize, Sensible leaves their pages out of the output by default. To extract those pages instead, name a catch-all document type in the API request's Fallback Type parameter. Generally, give the fallback document type an [LLM-based](doc:llm-based-methods) config, so it can extract from documents whose layouts you haven't seen:

- In fingerprint mode, Sensible extracts each run of consecutive unmatched pages as one document of the fallback type, and skips runs of blank pages. If no fingerprint matches, Sensible extracts the whole file as one document of the fallback type.
- In LLM mode, Sensible extracts each document that the LLM can't assign to any of the portfolio's document types as a document of the fallback type. Sensible also offers the fallback document type to the LLM as a document type to classify pages into, so give it a description that doesn't overlap the other document types' descriptions.

For an example of using a fallback document type in fingerprint mode, see [Fallback example](doc:portfolio#fallback-example).

### Fingerprints in LLM mode

A mortgage lender receives each loan file as one scanned portfolio: bank statements, appraisals, pay stubs, and letters from the borrower, in no fixed order. Pay stubs and letters share no text that fingerprints could match, so the lender segments the file with an LLM. Within the `bank_statements` document type, though, the lender writes a layout-based config with a fingerprint for each high-volume bank, and an LLM-based config without a fingerprint for every other bank. In an LLM-segmented portfolio, Sensible uses fingerprints to choose the config for each document. After the LLM segments the portfolio and assigns each document a document type, Sensible tests the document using the fingerprints in that document type's configs, as it does for a standalone document. The document type's [Fingerprint Mode](doc:fingerprint-mode) setting, `fallback_to_all` or `strict`, determines which configs run:

| Fingerprint test results | `fallback_to_all` (default) | `strict` |
| ------------------------ | --------------------------- | -------- |
| One or more configs' fingerprints pass | Sensible runs the configs that pass, and skips the configs without fingerprints. | Same as `fallback_to_all`. |
| No fingerprint passes, and some configs have no fingerprint | Sensible runs the configs without fingerprints. | Sensible skips the document, and reports its document type and page range in the extraction response's `errors` array. |
| No fingerprint passes, and every config has a fingerprint | Sensible runs all the configs. | Sensible skips the document and reports it in `errors`. |
| No config has a fingerprint | Sensible runs all the configs. | Sensible skips every document of the document type and reports each one in `errors`. |

Sensible doesn't extract a document that strict mode skips using the fallback document type.

In the loan file, `fallback_to_all` suits `bank_statements`: a credit union's statement passes no fingerprint, so the LLM-based config extracts it. Strict mode suits an `appraisals` document type whose only configs are layout-based configs for standard appraisal forms. Sensible skips an appraisal in another format and reports it in `errors`, rather than extracting it using a config written for a different form. For an example, see [Fingerprint mode example](doc:portfolio#fingerprint-mode-example).

{/* tested claims {"ids": ["llm_fingerprint_passing_configs_only", "llm_normal_runs_unfingerprinted", "llm_normal_all_fingerprinted_runs_all", "llm_strict_skips_and_reports", "llm_strict_no_fingerprinted_configs", "llm_strict_skip_not_fallback"]} */}

# Examples

## LLM example

The following example shows extracting three documents from a portfolio using LLMs to segment the documents. The portfolio contains a bank statement, a paystub, and a tax document. To try out the example, take the following steps:

1. Follow the steps in [Out-of-the-box extractions](doc:library-quickstart)  to add support for the **bank statements**, **1040s**, and **pay stubs** document types to your account.

   **Note:** Each out-of-the-box document type comes preconfigured with a description in its **Description** field to enable LLM-based portfolio segmentation. The descriptions are as follows:

   | document type   | Description                                                                                                                                |
   | --------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
   | bank statements | List of all transactions for a bank account over a set period                                                                              |
   | pay stubs       | Historic payments to employees                                                                                                             |
   | 1040s           | The standard individual income tax return form for U.S. taxpayers to report their annual income and calculate their federal tax liability. |

   For example, the following image shows the description for the `bank_statements` document type:

   ![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/portfolio_nav3.png)

2. Download the following example document:

| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_bank_paystub_tax.pdf) |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------- |

4. In the **Extract** tab, upload the example document, select **Portfolio**, select **LLM mode**, and select the document types you just added support for:

![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/portfolio_nav_2.png)

5. Click **Extract**.  After the extraction completes, you can navigate through the extraction results in the portfolio using the dropdown:

![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/portfolio_nav.png)

You should see results like the following:

#### Pages 1 - 2 | 1040s | 1040_2019

```json
{
  "year": {
    "type": "string",
    "value": "2020"
  },
  "filing_status.single": {
    "type": "boolean",
    "value": false
  },
  "filing_status.married_filing_jointly": {
    "type": "boolean",
    "value": true
  },
  "filing_status.married_filing_separately": {
    "type": "boolean",
    "value": false
  },
  "filing_status.head_of_household": {
    "type": "boolean",
    "value": false
  },
  "filing_status.qualifying_widow": {
    "type": "boolean",
    "value": false
  },
  "name": {
    "type": "string",
    "value": "Kevin Finnerty"
  },
  "ssn": {
    "type": "string",
    "value": "091-30-1116"
  },
    /* etc */
```

#### Pages 3 - 7 | bank_statements | wells_fargo_checking

```json
{
  "start_date": {
    "source": "07/14/2021",
    "value": "2021-07-14T00:00:00.000Z",
    "type": "date"
  },
  "end_date": {
    "source": "08/11/2021",
    "value": "2021-08-11T00:00:00.000Z",
    "type": "date"
  },
  "customer_name": {
    "type": "string",
    "value": "DOMINIC BOGDAN"
  },
  "customer_address": {
    "value": "111 LAKES RD\nSAN DEGO CA 11111",
    "type": "address"
  },
  "account_summary_table": null,

/* etc */
```

#### Pages 8 - 8 | pay_stubs | pay_stubs

```json
{
  "employer_name": {
    "value": "Delta Airlines",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "employee_name": {
    "value": "Clyde Drexler",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "employee_address": {
    "value": "1123 Drive street",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "pay_date": null,
  "pay_period_start_date": null,
  "pay_period_end_date": null,
  "net_pay": {
    "source": "$2,076.28",
    "value": 2076.28,
    "unit": "$",
    "type": "currency",
    "confidenceSignal": "confident_answer"
  },
```

## Fingerprint example

The following example shows extracting three one-page documents from a portfolio using fingerprints to segment the documents. The portfolio contains two car insurance quotes and one loss run.

<!-- code test {"testId": "fingerprint_example_portfolio", "segment_documents_with": "fingerprints", "description": "The two example fingerprints segment the portfolio into the documents the example response shows"} -->

### Config

**_Document type 1_**

- **doc type**: "auto_insurance_quotes"

- **config name**: "anyco"

- **config content:**

To the config in [Getting started with layout-based extractions](doc:getting-started), add the following fingerprint:

<!-- inline config {"fragment": "fingerprint", "doc_type": "auto_insurance_quotes", "config": "anyco"} -->

```json

  "fingerprint": {
    "tests": [
      {
        /* in combination, these matches are unique to the first page */
        "page": "first",
        "match": [[
          
            /* chained match array (nested array): succeeds only if Sensible finds all its Match objects
             on the same page, in order, on separate lines.
             Here, "anycocarinsurance.com" must occur before "outline of quoted" */

            {
              "text": "outline of quoted",
              "type": "startsWith"
            },
                     
                                 {
              "text": "deductible",
              "type": "includes"
            },
          
        ]]
      },
      {
        /* in combination, these matches are unique to the last page. the example
         is a one-page document, so `first` and `last` are the same page  */
        
        "page": "last",
        "match": [
             /* flat array: succeeds if Sensible finds all its Match objects
             on the same page, but they can be in any order and don't need to be on separate lines.
             Here, the two matches are specified out of order and occur on
              one line that characteristically ends the document
              */
           
                       
            {
              "text": "for a full explanation of coverages",
              "type": "includes"
            },
                        {
              "text": "please be sure to review your contract ",
              "type": "includes"
            }
            
                     
                                
          
        ]
      }
    ]
  },
```

**_Document type 2_**

- **doc type**: "loss_run_reports"

- **config name**: "acme"

- **config content:**

To the config in the [Example loss run](doc:sections-example-loss-run) topic, add the following fingerprint:

<!-- inline config {"fragment": "fingerprint", "doc_type": "loss_run_reports", "config": "acme"} -->

```json
"fingerprint": {
  "tests": [
    {
      /* in combination, these matches are unique to the first page */
      "page": "first",
      "match": [
        /* flat array: All the Match objects must be on the same page, but they can be in any order and don't need to be on separate lines */
        {
          "text": "claimant",
          "type": "includes"
        },
        {
          /* because this is a flat array, this match succeeds even though the matches are out of order. matches are on separate lines in this example, but in flat arrays can succeed on the same line. */
          "text": "within 90 days",
          "type": "includes"
        }
      ]
    },
    {
      /* this match is unique to the last page. the example
         is a one-page document, so `first` and `last` are the same page
      */
      "page": "last",
      "match": [

        {
    
          "text": "total claims",
          "type": "includes"
        }
      ]
    }
  ]
},
```

### Example document

<!-- inline document -->
| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio.pdf) |
| ---------------- | --------------------------------------------------------------------------------------------------------- |

### Output

For the preceding configurations, doc types, and example document portfolio, the following asynchronous request returns a list of document extractions:

1. Make an extraction request. For example, through the API:

```
curl --request POST 'https://api.sensible.so/v0/extract_from_url' \
  --header "Authorization: Bearer $SENSIBLE_API_KEY" \
  --header 'Content-Type: application/json' \
  --data-raw '{"document_url":"https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio.pdf","types":["auto_insurance_quotes","loss_run_reports"]}'
```

2. This request returns an extraction ID. Use it to retrieve the extractions by replacing _YOUR_EXTRACTION_ID_ with the returned ID in the following example code:

```
curl --request GET 'https://api.sensible.so/v0/documents/YOUR_EXTRACTION_ID' \
--header 'Authorization: Bearer YOUR_API_KEY'
```

The response contains extractions from three documents:

<!-- inline output -->
```json
{
    "id": "56a27285-9465-4781-82d1-3010bd5c589f",
    "created": "2024-09-26T19:26:13.492Z",
    "completed": "2024-09-26T19:26:21.691Z",
    "status": "COMPLETE",
    "types": [
        "auto_insurance_quotes",
        "loss_run_reports"
    ],
    "environment": "production",
    "documents": [
        {
            "documentType": "auto_insurance_quotes",
            "configuration": "anyco",
            "startPage": 0,
            "endPage": 0,
            "output": {
                "parsedDocument": {
                    "bodily_injury_premium": {
                        "source": "$100",
                        "value": 100,
                        "unit": "$",
                        "type": "currency",
                        "confidenceSignal": "confident_answer"
                    },
                    "customer_service_phone": {
                        "value": "18001234567",
                        "type": "string",
                        "confidenceSignal": "confident_answer"
                    },
                    "policy_period": {
                        "type": "string",
                        "value": "April 14, 2021 - Oct 14, 2021"
                    },
                    "comprehensive_premium": {
                        "source": "$150",
                        "value": 150,
                        "unit": "$",
                        "type": "currency"
                    },
                    "policy_number": {
                        "type": "string",
                        "value": "123456789"
                    }
                },
                "configuration": "anyco",
                "validations": [],
                "coverage": 1,
                "fileMetadata": {
                    "info": {
                        "modification_date": "2021-09-29T10:51:49.000-07:00"
                    }
                },
                "errors": [],
                "needsReview": false,
                "classificationSummary": [
                    {
                        "configuration": "anyco",
                        "score": {
                            "score": 5,
                            "coverage": 1,
                            "fieldsPresent": 5,
                            "penalties": 0
                        }
                    }
                ],
                "validation_summary": {
                    "fields": 5,
                    "fields_present": 5,
                    "errors": 0,
                    "warnings": 0,
                    "skipped": 0
                }
            }
        },
        {
            "documentType": "auto_insurance_quotes",
            "configuration": "anyco",
            "startPage": 1,
            "endPage": 1,
            "output": {
                "parsedDocument": {
                    "bodily_injury_premium": {
                        "source": "$90",
                        "value": 90,
                        "unit": "$",
                        "type": "currency",
                        "confidenceSignal": "confident_answer"
                    },
                    "customer_service_phone": {
                        "value": "18001234567",
                        "type": "string",
                        "confidenceSignal": "confident_answer"
                    },
                    "policy_period": {
                        "type": "string",
                        "value": "May 20, 2021 - Nov 20,"
                    },
                    "comprehensive_premium": {
                        "source": "$130",
                        "value": 130,
                        "unit": "$",
                        "type": "currency"
                    },
                    "policy_number": {
                        "type": "string",
                        "value": "987654321"
                    }
                },
                "configuration": "anyco",
                "validations": [],
                "coverage": 1,
                "fileMetadata": {
                    "info": {
                        "modification_date": "2021-09-29T10:51:49.000-07:00"
                    }
                },
                "errors": [],
                "needsReview": false,
                "classificationSummary": [
                    {
                        "configuration": "anyco",
                        "score": {
                            "score": 5,
                            "coverage": 1,
                            "fieldsPresent": 5,
                            "penalties": 0
                        }
                    }
                ],
                "validation_summary": {
                    "fields": 5,
                    "fields_present": 5,
                    "errors": 0,
                    "warnings": 0,
                    "skipped": 0
                }
            }
        },
        {
            "documentType": "loss_run_reports",
            "configuration": "acme",
            "startPage": 2,
            "endPage": 2,
            "output": {
                "parsedDocument": {
                    "total_unprocessed_claims": {
                        "source": "5",
                        "value": 5,
                        "type": "number"
                    },
                    "monthly_total_unprocessed_claims": [
                        {
                            "type": "string",
                            "value": "Sept unprocessed claims: 2"
                        },
                        {
                            "type": "string",
                            "value": "Oct unprocessed claims: 1"
                        },
                        {
                            "type": "string",
                            "value": "Nov unprocessed claims: 2"
                        }
                    ],
                    "unprocessed_sept_oct_claims_sections": [
                        {
                            "claim_number": {
                                "source": "1223456789",
                                "value": 1223456789,
                                "type": "number"
                            },
                            "phone_number": {
                                "type": "phoneNumber",
                                "source": "512 409 8765",
                                "value": "+15124098765"
                            },
                            "_everything_in_this_section": {
                                "type": "string",
                                "value": "Claim number: 1223456789 Claimant last name: Diaz Date of claim 09/15/2021 Phone number 512 409 8765"
                            }
                        },
                        {
                            "claim_number": {
                                "source": "9876543211",
                                "value": 9876543211,
                                "type": "number"
                            },
                            "phone_number": null,
                            "_everything_in_this_section": {
                                "type": "string",
                                "value": "Claim number: 9876543211 Claimant last name: Badawi Date of claim 09/08/2021 Phone number"
                            }
                        },
                        {
                            "claim_number": {
                                "source": "6785439210",
                                "value": 6785439210,
                                "type": "number"
                            },
                            "phone_number": {
                                "type": "phoneNumber",
                                "source": "505 238 8765",
                                "value": "+15052388765"
                            },
                            "_everything_in_this_section": {
                                "type": "string",
                                "value": "Claim number: 6785439210 Claimant last name: Levy Date of claim 10/03/2021 Phone number 505 238 8765"
                            }
                        }
                    ]
                },
                "configuration": "acme",
                "validations": [],
                "coverage": 0.9090909090909091,
                "fileMetadata": {
                    "info": {
                        "modification_date": "2021-09-29T10:51:49.000-07:00"
                    }
                },
                "errors": [],
                "needsReview": false,
                "classificationSummary": [
                    {
                        "configuration": "acme",
                        "score": {
                            "score": 10,
                            "coverage": 0.9090909090909091,
                            "fieldsPresent": 10,
                            "penalties": 0
                        }
                    }
                ],
                "validation_summary": {
                    "fields": 7,
                    "fields_present": 7,
                    "errors": 0,
                    "warnings": 0,
                    "skipped": 0
                }
            }
        }
    ],
    "page_count": 3,
    "validation_summary": {
        "fields": 17,
        "fields_present": 17,
        "errors": 0,
        "warnings": 0,
        "skipped": 0
    },
    "download_url": "REDACTED",
    "coverage": 0.9696969696969697,
    "charged": 3,
    "version_id": "2ZjsLpUxhkv4SqiHxugHKXNhbV_S1jah",
    "reviewStatuses": [
        null,
        null,
        null
    ]
}
```

<!-- expect {"compare": "documents"} -->
<!-- code test end -->

## Fallback example

The following example shows extracting pages that no fingerprint matches by naming a fallback document type. The portfolio contains the car insurance quote and the loss run from the [Fingerprint example](doc:portfolio#fingerprint-example), interleaved with an invoice and a bank statement that no fingerprint matches. A third document type, `other_documents`, has an LLM-based config without a fingerprint that extracts basic facts from any document.

{/* tested claims {"ids": ["fallback_consecutive_run", "fallback_blank_run_skipped", "fallback_llm_unknown", "portfolio_error_no_page_range", "fallback_generate_upload_url"]} */}

{/* code test {"testId": "extract_fallback_example_output", "segment_documents_with": "fingerprints", "fallback_type": "other_documents", "description": "The fallback document type extracts the pages no fingerprint matches, with the page's own catch_all config"} */}

### Config

**_Document types 1 and 2_**

Create the `auto_insurance_quotes` and `loss_run_reports` document types and their configs as described in the [Fingerprint example](doc:portfolio#fingerprint-example).

**_Document type 3_**

- **doc type**: "other_documents"

- **config name**: "catch_all"

- **config content:**

{/* inline config {"doc_type": "other_documents", "config": "catch_all"} */}
```json
{
  /* no fingerprint: in a portfolio, this config runs only on pages
     that the fallback_type parameter routes to it, for example, the invoice on page 1 */
  "fields": [
    {
      "method": {
        "id": "queryGroup", /* LLM-based method, so the config works on documents with layouts you haven't seen, such as an invoice or a bank statement */
        "queries": [
          {
            "id": "document_type", /* user-friendly ID for extracted target data */
            "description": "what kind of document is this, for example invoice, lease, or bank statement?",
            "type": "string" /* Sensible formats extracted data as this data type, or returns null if it doesn't recognize extracted data as the specified type */
          },
          {
            "id": "issuer",
            "description": "the name of the company or organization that issued this document",
            "type": "string"
          },
          {
            "id": "document_date",
            "description": "the document's main date, such as its issue date or statement date",
            "type": "date"
          }
        ]
      }
    }
  ]
}
```

### Example document

The example portfolio has four one-page documents, in this order: an invoice, a car insurance quote, a bank statement, and a loss run.

{/* inline document */}
| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_fallback.pdf) |
| ---------------- | ------------------------------------------------------------------------------------------------------------------ |

### Output

For the preceding configurations, doc types, and example document portfolio, the following asynchronous request returns a list of document extractions:

1. Make an extraction request that names `other_documents` as the fallback. For example, through the API:

```
curl --request POST 'https://api.sensible.so/v0/extract_from_url' \
  --header "Authorization: Bearer $SENSIBLE_API_KEY" \
  --header 'Content-Type: application/json' \
  --data-raw '{"document_url":"https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_fallback.pdf","types":["auto_insurance_quotes","loss_run_reports","other_documents"],"segment_documents_with":"fingerprints","fallback_type":"other_documents"}'
```

2. This request returns an extraction ID. Use it to retrieve the extractions by replacing _YOUR_EXTRACTION_ID_ with the returned ID in the following example code:

```
curl --request GET 'https://api.sensible.so/v0/documents/YOUR_EXTRACTION_ID' \
--header 'Authorization: Bearer YOUR_API_KEY'
```

The response contains extractions from four documents. The fingerprints match pages 2 and 4, and Sensible extracts pages 1 and 3 using the fallback document type. The following excerpts show each document's `parsedDocument`. In the response, `startPage` and `endPage` are zero-based, so page 1 is `"startPage": 0`.

#### Pages 1 - 1 | other_documents | catch_all

```json
{
  "document_type": {
    "value": "invoice",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "issuer": {
    "value": "Anyco inc",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "document_date": {
    "source": "06/21/21",
    "value": "2021-06-21T00:00:00.000Z",
    "type": "date",
    "confidenceSignal": "confident_answer"
  }
}
```

#### Pages 2 - 2 | auto_insurance_quotes | anyco

```json
{
  "bodily_injury_premium": {
    "source": "$100",
    "value": 100,
    "unit": "$",
    "type": "currency",
    "confidenceSignal": "confident_answer"
  },
  "policy_number": {
    "type": "string",
    "value": "123456789"
  }
  /* etc */
}
```

#### Pages 3 - 3 | other_documents | catch_all

```json
{
  "document_type": {
    "value": "bank statement",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "issuer": {
    "value": "First Best Bank",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "document_date": {
    "source": "March 31, 2023",
    "value": "2023-03-31T00:00:00.000Z",
    "type": "date",
    "confidenceSignal": "confident_answer"
  }
}
```

#### Pages 4 - 4 | loss_run_reports | acme

```json
{
  "total_unprocessed_claims": {
    "source": "5",
    "value": 5,
    "type": "number"
  }
  /* etc */
}
```

If you leave out the Fallback Type parameter, the response contains only the two documents on pages 2 and 4. In the response's `errors` array, Sensible reports that `other_documents` has no fingerprints, so it can't match any page.

{/* fixture {"name": "fixture_fallback_auto_insurance_quotes"} */}
{/* fixture {"name": "fixture_fallback_loss_run_reports"} */}
{/* expect {"compare": "documents", "documents": [["catch_all", 1, 1], ["fixture_anyco", 2, 2], ["catch_all", 3, 3], ["fixture_acme", 4, 4]]} */}
{/* code test end */}

## Fingerprint mode example

The following example shows choosing a config for each document that the LLM segments, using fingerprints. The portfolio contains two insurance quotes: an auto insurance quote from Anyco, and a general liability quote from another insurer. The `insurance_quotes` document type has a layout-based config with a fingerprint for Anyco quotes, and an LLM-based config without a fingerprint for quotes from any other insurer.

{/* tested claims {"ids": ["fingerprint_mode_example_output", "fingerprint_mode_example_strict_output"]} */}

### Config

**_Document type_**

- **doc type**: `insurance_quotes`

- **Description**: "An insurance quote that lists the coverages, limits, and premiums an insurer offers for a policy"

- **Fingerprint mode**: `fallback_to_all`

**_Config 1_**

- **config name**: `anyco`

- **config content:**

```json
{
  "fields": [
    {
      "id": "policy_number",
      "anchor": { /* an anchor is text that always occurs in the same position relative to your target data. */
        "match": {
          "text": "policy number",
          "type": "startsWith" /* line must start with the match */
        }
      },
      "method": {
        "id": "box" /* extracts all lines inside a box */
      }
    },
    {
      "id": "comprehensive_premium",
      "anchor": "comprehensive",
      "type": "currency",
      "method": {
        "id": "row", /* target data to extract is distributed on same horizontal line as anchor */
        "position": "right", /* default: right. target data is to left or right of anchor. enums: left | right. */
        "tiebreaker": "second" /* the row has a deductible, then a premium. extract the second non-empty cell to the right of the anchor, the premium */
      }
    }
  ],
  /* in LLM mode, Sensible tests this fingerprint on each document
     the LLM classifies as an insurance quote */
  "fingerprint": { /* optional. Sensible skips this config if these tests fail, improving performance when you have multiple configs */
    "tests": [ /* array of tests; for standalone documents, the config passes if Sensible finds 50% or more of the matches */
      {
        "type": "includes", /* match types: startsWith | endsWith | includes | equals | regex */
        "text": "anyco auto insurance" /* string to match */
      },
      {
        "type": "startsWith",
        "text": "outline of quoted"
      }
    ]
  }
}
```

**_Config 2_**

- **config name**: `any_insurer`

- **config content:**

```json
{
  /* no fingerprint: in fallback_to_all Fingerprint Mode, this config runs on the quotes
     that fail the anyco fingerprint, for example, the general liability quote on pages 2-3 */
  "fields": [
    {
      "method": {
        "id": "queryGroup", /* LLM-based method, so the config works on quotes with layouts you haven't seen */
        "queries": [
          {
            "id": "insurer",
            "description": "name of the insurance company that issues the quoted policy"
          },
          {
            "id": "policy_period",
            "description": "policy period or effective dates"
          },
          {
            "id": "each_occurrence_limit",
            "description": "each occurrence limit of liability",
            "type": "currency"
          }
        ]
      }
    }
  ]
}
```

### Example document

The example portfolio has two documents, in this order: a one-page Anyco auto insurance quote, and a two-page general liability quote.

| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_insurance_quotes.pdf) |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------- |

### Output

For the preceding configurations, doc type, and example document portfolio, the following asynchronous request returns a list of document extractions:

1. Make an extraction request that segments documents with an LLM. For example, through the API:

```
curl --request POST 'https://api.sensible.so/v0/extract_from_url' \
  --header "Authorization: Bearer $SENSIBLE_API_KEY" \
  --header 'Content-Type: application/json' \
  --data-raw '{"document_url":"https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_insurance_quotes.pdf","types":["insurance_quotes"],"segment_documents_with":"llm"}'
```

2. This request returns an extraction ID. Use it to retrieve the extractions by replacing _YOUR_EXTRACTION_ID_ with the returned ID in the following example code:

```
curl --request GET 'https://api.sensible.so/v0/documents/YOUR_EXTRACTION_ID' \
--header 'Authorization: Bearer YOUR_API_KEY'
```

The response contains extractions from two documents. The LLM classifies both quotes as `insurance_quotes`. The `anyco` fingerprint passes for page 1 and fails for pages 2 and 3, so Sensible extracts pages 2 and 3 using the config without a fingerprint. The following excerpts show each document's `parsedDocument`. In the response, `startPage` and `endPage` are zero-based, so page 1 is `"startPage": 0`.

#### Pages 1 - 1 | `insurance_quotes` | `anyco`

```json
{
  "policy_number": {
    "type": "string",
    "value": "123456789"
  },
  "comprehensive_premium": {
    "source": "$150",
    "value": 150,
    "unit": "$",
    "type": "currency"
  }
}
```

#### Pages 2 - 3 | `insurance_quotes` | `any_insurer`

```json
{
  "insurer": {
    "value": "Northfield Mutual Insurance Company",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "policy_period": {
    "value": "12/01/2026 to 12/01/2027",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "each_occurrence_limit": {
    "source": "$1,000,000",
    "value": 1000000,
    "unit": "$",
    "type": "currency",
    "confidenceSignal": "confident_answer"
  }
}
```

If you set the document type's Fingerprint Mode to strict, the response contains only the Anyco quote. Sensible skips the general liability quote and reports it in the response's `errors` array:

```json
"errors": [
  {
    "documentType": "insurance_quotes",
    "startPage": 1,
    "endPage": 2,
    "error": "No fingerprints match for this PDF and fingerprint_mode is set to strict"
  }
]
```