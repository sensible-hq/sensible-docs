# Calls and responses from the 2026-11-30 batch API tests

Every call behind this folder's evidence, as a curl command you can paste into a terminal, followed by the response it got on 2026-11-30. `build_transcript.py` writes this file from the saved request and response files in `files/`, so the request bodies are the ones that ran. All calls go to production.

Before you start:

- Run the commands from the root of the sensible-docs repo, in one terminal session: later commands use variables earlier ones set.
- The example uses `$SENSIBLE_API_KEY`, whose account has the out-of-the-box **bank statements**, **pay stubs**, and **1040s** document types.
- The parameter rules use `$SENSIBLE_TEST_API_KEY`, the docs test account, which has **1040s**.
- You need `curl` and `jq`.

Your IDs differ from the ones in the saved responses. Signed upload URLs in the saved responses have their query strings removed.

## The page's example

### 1. Create the batch

Saves the batch ID in `BATCH_ID`.

```bash
BATCH_ID=$(curl -s 'https://api.sensible.so/v0/extract/batch' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer $SENSIBLE_API_KEY" \
  --data '{
    "documentNames": ["portfolio_bank_paystub_tax.pdf"],
    "contentTypes": ["application/pdf"],
    "description": "loan application portfolios",
    "portfolioDocTypes": ["bank_statements", "pay_stubs", "1040s"],
    "segmentDocumentsWith": "llm"
}' | jq -r .)
echo "$BATCH_ID"
```

Response on 2026-11-30 (`files/response_portfolio_example_create.json`):

```json
"fbdab6c5-7e17-480a-b2c2-52c207f27df2"
```

### 2. Get the upload URL

Saves the URL for document index 0 in `UPLOAD_URL`. This endpoint takes `GET`.

```bash
UPLOAD_URL=$(curl -s "https://api.sensible.so/v0/extract/batch/upload_urls/$BATCH_ID/0/0" \
  --header "Authorization: Bearer $SENSIBLE_API_KEY" | jq -r '.[0]')
echo "$UPLOAD_URL"
```

Response on 2026-11-30 (`files/response_portfolio_example_upload_urls.json`):

```json
[
  "https://sensible-so-prod-green-eph-utility-bucket-us-west-2.s3.us-west-2.amazonaws.com/EXTRACTION_UPLOAD/32cfa0f0-7a5b-4fd1-a79c-09f4a7fceab9/MULTIDOC_EXTRACTION/cce2533d-dcde-42d6-b71d-18a411aed35a?<signed query string removed>"
]
```

### 3. Upload the document

Uploading starts the extraction. Expect `HTTP 200` with an empty body.

```bash
curl -s -w 'HTTP %{http_code}\n' --request PUT "$UPLOAD_URL" \
  --header 'Content-Type: application/pdf' \
  --data-binary @assets/pdfs/portfolio_bank_paystub_tax.pdf
```

### 4. Wait for the batch

Checks the batch every 15 seconds until no extraction is waiting, then prints it. The extraction took about 90 seconds.

```bash
until [ "$(curl -s "https://api.sensible.so/v0/extract/batch/$BATCH_ID" --header "Authorization: Bearer $SENSIBLE_API_KEY" | jq .waiting)" = 0 ]; do sleep 15; done
curl -s "https://api.sensible.so/v0/extract/batch/$BATCH_ID" --header "Authorization: Bearer $SENSIBLE_API_KEY" | jq .
```

Response on 2026-11-30 (`files/response_portfolio_example_batch.json`):

```json
{
  "id": "fbdab6c5-7e17-480a-b2c2-52c207f27df2",
  "description": "loan application portfolios",
  "extraction_ids": [
    "cce2533d-dcde-42d6-b71d-18a411aed35a"
  ],
  "waiting": 0
}
```

### 5. Get the extraction

Prints the segmentation the page's Output block shows. To see the whole response, drop the `jq` filter.

```bash
EXTRACTION_ID=$(curl -s "https://api.sensible.so/v0/extract/batch/$BATCH_ID" --header "Authorization: Bearer $SENSIBLE_API_KEY" | jq -r '.extraction_ids[0]')
curl -s "https://api.sensible.so/v0/documents/$EXTRACTION_ID" --header "Authorization: Bearer $SENSIBLE_API_KEY" \
  | jq '{status, documents: [.documents[] | {documentType, configuration, startPage, endPage}]}'
```

Response on 2026-11-30 (`files/response_portfolio_example.json`):

<details><summary>Long response; click to expand</summary>

```json
{
  "id": "cce2533d-dcde-42d6-b71d-18a411aed35a",
  "created": "2026-11-30T22:53:03.611Z",
  "uploaded": "2026-11-30T22:54:16.759Z",
  "processing_started": "2026-11-30T22:54:16.940Z",
  "completed": "2026-11-30T22:54:30.949Z",
  "status": "COMPLETE",
  "types": [
    "bank_statements",
    "pay_stubs",
    "1040s"
  ],
  "segment_documents_with": "llm",
  "environment": "production",
  "document_name": "portfolio_bank_paystub_tax.pdf",
  "documents": [
    {
      "documentType": "1040s",
      "configuration": "1040_2019",
      "startPage": 0,
      "endPage": 1,
      "output": {
        "parsedDocument": {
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
          "spouse_name": {
            "type": "string",
            "value": "Carmella Finnerty"
          },
          "spouse_ssn": {
            "type": "string",
            "value": "772-98-1129"
          },
          "home_street_address": {
            "type": "string",
            "value": "4880 Combe Street"
          },
          "home_apartment_number": null,
          "home_city_state_zipcode": {
            "type": "string",
            "value": "Newark, New Jersey 99033"
          },
          "wages_salaries_tips": {
            "source": "502,213",
            "value": 502213,
            "type": "number"
          },
          "tax_exempt_interest": null,
          "taxable_interest": {
            "source": "2,049",
            "value": 2049,
            "type": "number"
          },
          "qualified_dividends": {
            "source": "25",
            "value": 25,
            "type": "number"
          },
          "ordinary_dividends": {
            "source": "69",
            "value": 69,
            "type": "number"
          },
          "ira_distributions": null,
          "ira_distributions_taxable_amount": null,
          "pensions_and_annuities": null,
          "pensions_and_annuities_taxable_amount": null,
          "social_security_benefits": null,
          "social_security_benefits_taxable_amount": null,
          "capital_gain_or_loss": {
            "source": "7",
            "value": 7,
            "type": "number"
          },
          "other_income": {
            "source": "0",
            "value": 0,
            "type": "number"
          },
          "total_income": {
            "source": "504,331",
            "value": 504331,
            "type": "number"
          },
          "adjustments_to_income": null,
          "adjusted_gross_income": {
            "source": "504,331",
            "value": 504331,
            "type": "number"
          },
          "standard_deduction": {
            "source": "24,800",
            "value": 24800,
            "type": "number"
          },
          "qualified_business_deduction": {
            "source": "13",
            "value": 13,
            "type": "number"
          },
          "taxable_income": {
            "source": "479,531",
            "value": 479531,
            "type": "number"
          },
          "tax": null,
          "child_tax_credit": {
            "source": "19",
            "value": 19,
            "type": "number"
          },
          "other_tax_including_self_employment": {
            "source": "0",
            "value": 0,
            "type": "number"
          },
          "total_tax": {
            "source": "32",
            "value": 32,
            "type": "number"
          },
          "federal_income_tax_withheld": null,
          "earned_income_credit": {
            "source": "27",
            "value": 27,
            "type": "number"
          },
          "additional_child_tax_credit": {
            "source": "28",
            "value": 28,
            "type": "number"
          },
          "american_opportunity_credit": {
            "source": "29",
            "value": 29,
            "type": "number"
          },
          "total_other_payments": {
            "source": "32",
            "value": 32,
            "type": "number"
          },
          "total_payments": {
            "source": "500",
            "value": 500,
            "type": "number"
          },
          "overpaid_amount": {
            "source": "468",
            "value": 468,
            "type": "number"
          },
          "overpaid_refund_amount": {
            "source": "0",
            "value": 0,
            "type": "number"
          },
          "routing_number": {
            "type": "string",
            "value": "X X X X X X X X X"
          },
          "account_type.checking": {
            "type": "boolean",
            "value": false
          },
          "account_type.savings": {
            "type": "boolean",
            "value": false
          },
          "account_number": {
            "type": "string",
            "value": "X X X X X X X X X X X X X X X X X"
          },
          "amount_you_owe": null,
          "estimated_tax_penalty": {
            "source": "38",
            "value": 38,
            "type": "number"
          },
          "signed": {
            "type": "boolean",
            "value": false
          },
          "signed_date": null,
          "spouse_signed": {
            "type": "boolean",
            "value": false
          },
          "spouse_signed_date": null
        },
        "configuration": "1040_2019",
        "validations": [],
        "coverage": 0.7407407407407407,
        "fileMetadata": {
          "info": {
            "modification_date": "2023-11-27T12:43:54.000-07:00"
          }
        },
        "errors": [],
        "needsReview": false,
        "classificationSummary": [
          {
            "configuration": "1040_2018",
            "score": {
              "score": 33,
              "coverage": 0.6111111111111112,
              "fieldsPresent": 33,
              "penalties": 0
            }
          },
          {
            "configuration": "1040_2019",
            "score": {
              "score": 40,
              "coverage": 0.7407407407407407,
              "fieldsPresent": 40,
              "penalties": 0
            }
          },
          {
            "configuration": "1040_2020",
            "score": {
              "score": 33,
              "coverage": 0.6111111111111112,
              "fieldsPresent": 33,
              "penalties": 0
            }
          },
          {
            "configuration": "1040_2021",
            "score": {
              "score": 34,
              "coverage": 0.6296296296296297,
              "fieldsPresent": 34,
              "penalties": 0
            }
          },
          {
            "configuration": "1040_2022",
            "score": {
              "score": 33,
              "coverage": 0.42857142857142855,
              "fieldsPresent": 33,
              "penalties": 0
            }
          },
          {
            "configuration": "senior_1040_2020",
            "score": {
              "score": 33,
              "coverage": 0.6111111111111112,
              "fieldsPresent": 33,
              "penalties": 0
            }
          }
        ],
        "validation_summary": {
          "fields": 54,
          "fields_present": 40,
          "errors": 0,
          "warnings": 0,
          "skipped": 0
        }
      },
      "configuration_version": "8lBh72BSt_meneApKwXr.BgmLFMUWqiC"
    },
    {
      "documentType": "bank_statements",
      "configuration": "wells_fargo_checking",
      "startPage": 2,
      "endPage": 6,
      "output": {
        "parsedDocument": {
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
          "accounts": [
            {
              "account_type": {
                "type": "string",
                "value": "Essential Checking"
              },
              "account_number": null,
              "beginning_balance": {
                "source": "3,082.80",
                "value": 3082.8,
                "unit": "$",
                "type": "currency"
              },
              "deposits": {
                "source": "24,163.03",
                "value": 24163.03,
                "unit": "$",
                "type": "currency"
              },
              "withdrawals": {
                "source": "26,557.01",
                "value": 26557.01,
                "unit": "$",
                "type": "currency"
              },
              "end_balance": {
                "source": "688.82",
                "value": 688.82,
                "unit": "$",
                "type": "currency"
              },
              "deposits_table": [
                {
                  "date": {
                    "value": "7/15",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "167.00",
                    "value": 167,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "3,764.53",
                    "value": 3764.53,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/23",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "7,189.15",
                    "value": 7189.15,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/23",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "123.45",
                    "value": 123.45,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/27",
                    "type": "string"
                  },
                  "description": {
                    "value": "s",
                    "type": "string"
                  },
                  "amount": {
                    "source": "4,961.00",
                    "value": 4961,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/29",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "2.69",
                    "value": 2.69,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/30",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "3,772.62",
                    "value": 3772.62,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "1,300.00",
                    "value": 1300,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/4",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "75.00",
                    "value": 75,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/5",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "194.36",
                    "value": 194.36,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/6",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "2,613.23",
                    "value": 2613.23,
                    "unit": "$",
                    "type": "currency"
                  }
                }
              ],
              "withdrawals_table": [
                {
                  "date": {
                    "value": "7/14",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "10.00",
                    "value": 10,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/14",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "11.77",
                    "value": 11.77,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/15",
                    "type": "string"
                  },
                  "description": {
                    "value": "n",
                    "type": "string"
                  },
                  "amount": {
                    "source": "3.45",
                    "value": 3.45,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/15",
                    "type": "string"
                  },
                  "description": {
                    "value": "co",
                    "type": "string"
                  },
                  "amount": {
                    "source": "70.66",
                    "value": 70.66,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/15",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "44.24",
                    "value": 44.24,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/15",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "101.93",
                    "value": 101.93,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/15",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "1,400.00",
                    "value": 1400,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "14.99",
                    "value": 14.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "11.88",
                    "value": 11.88,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "58.26",
                    "value": 58.26,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "5.00",
                    "value": 5,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "1,300.00",
                    "value": 1300,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "8.80",
                    "value": 8.8,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/16",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "167.00",
                    "value": 167,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "2.99",
                    "value": 2.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "212.83",
                    "value": 212.83,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "39.99",
                    "value": 39.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "198.59",
                    "value": 198.59,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "295.82",
                    "value": 295.82,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "4.00",
                    "value": 4,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "55.84",
                    "value": 55.84,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "10.00",
                    "value": 10,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "65.00",
                    "value": 65,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "35.26",
                    "value": 35.26,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": {
                    "value": "k",
                    "type": "string"
                  },
                  "amount": {
                    "source": "1,300.00",
                    "value": 1300,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "149.11",
                    "value": 149.11,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "150.00",
                    "value": 150,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/19",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "250.00",
                    "value": 250,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/20",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "8.86",
                    "value": 8.86,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/20",
                    "type": "string"
                  },
                  "description": {
                    "value": "A",
                    "type": "string"
                  },
                  "amount": {
                    "source": "19.88",
                    "value": 19.88,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/20",
                    "type": "string"
                  },
                  "description": {
                    "value": "Check",
                    "type": "string"
                  },
                  "amount": {
                    "source": "399.14",
                    "value": 399.14,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/21",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "29.18",
                    "value": 29.18,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/22",
                    "type": "string"
                  },
                  "description": {
                    "value": "e",
                    "type": "string"
                  },
                  "amount": {
                    "source": "36.00",
                    "value": 36,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/22",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "33.48",
                    "value": 33.48,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/22",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "17.02",
                    "value": 17.02,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/23",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "8.00",
                    "value": 8,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": {
                    "value": "8",
                    "type": "string"
                  },
                  "amount": {
                    "source": "195.28",
                    "value": 195.28,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "93.98",
                    "value": 93.98,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "18.44",
                    "value": 18.44,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "113.68",
                    "value": 113.68,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "219.93",
                    "value": 219.93,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "10.00",
                    "value": 10,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "250.00",
                    "value": 250,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "400.00",
                    "value": 400,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/26",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "2,500.00",
                    "value": 2500,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/27",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "45.85",
                    "value": 45.85,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/27",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "600.00",
                    "value": 600,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/27",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "3,123.43",
                    "value": 3123.43,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/28",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "11.99",
                    "value": 11.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/30",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "54.99",
                    "value": 54.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "7/30",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "10.89",
                    "value": 10.89,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "98.09",
                    "value": 98.09,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "18.99",
                    "value": 18.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "82.12",
                    "value": 82.12,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "56.40",
                    "value": 56.4,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "255.25",
                    "value": 255.25,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "102.20",
                    "value": 102.2,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "145.37",
                    "value": 145.37,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "10.00",
                    "value": 10,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "53.56",
                    "value": 53.56,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "35.00",
                    "value": 35,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "2.18",
                    "value": 2.18,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "11.06",
                    "value": 11.06,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "800.00",
                    "value": 800,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "215.62",
                    "value": 215.62,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "250.00",
                    "value": 250,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/2",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "1,500.00",
                    "value": 1500,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/3",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "15.99",
                    "value": 15.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/5",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "7.99",
                    "value": 7.99,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/5",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "250.00",
                    "value": 250,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/5",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "20.00",
                    "value": 20,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/6",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "3.00",
                    "value": 3,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/6",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "83.00",
                    "value": 83,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/6",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "4,961.98",
                    "value": 4961.98,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "176.66",
                    "value": 176.66,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "146.82",
                    "value": 146.82,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "13.87",
                    "value": 13.87,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "88.00",
                    "value": 88,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "25.96",
                    "value": 25.96,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "16.86",
                    "value": 16.86,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "35.53",
                    "value": 35.53,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "42.19",
                    "value": 42.19,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "7.00",
                    "value": 7,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "74.19",
                    "value": 74.19,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "150.00",
                    "value": 150,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "810.00",
                    "value": 810,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/9",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "1,300.00",
                    "value": 1300,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/10",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "161.45",
                    "value": 161.45,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/10",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "100.00",
                    "value": 100,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/10",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "250.00",
                    "value": 250,
                    "unit": "$",
                    "type": "currency"
                  }
                },
                {
                  "date": {
                    "value": "8/11",
                    "type": "string"
                  },
                  "description": null,
                  "amount": {
                    "source": "3.25",
                    "value": 3.25,
                    "unit": "$",
                    "type": "currency"
                  }
                }
              ],
              "transaction_table": null
            }
          ]
        },
        "configuration": "wells_fargo_checking",
        "validations": [],
        "coverage": 0.6949685534591195,
        "fileMetadata": {
          "info": {
            "modification_date": "2023-11-27T12:43:54.000-07:00"
          }
        },
        "errors": [],
        "needsReview": false,
        "classificationSummary": [
          {
            "configuration": "wells_fargo_checking",
            "score": {
              "score": 221,
              "coverage": 0.6949685534591195,
              "fieldsPresent": 221,
              "penalties": 0
            }
          },
          {
            "configuration": "wells_fargo_combined_statement_of_accounts",
            "score": {
              "score": 4,
              "coverage": 0.6666666666666666,
              "fieldsPresent": 4,
              "penalties": 0
            }
          },
          {
            "configuration": "wells_fargo_savings",
            "score": {
              "score": 221,
              "coverage": 0.6949685534591195,
              "fieldsPresent": 221,
              "penalties": 0
            }
          }
        ],
        "validation_summary": {
          "fields": 6,
          "fields_present": 5,
          "errors": 0,
          "warnings": 0,
          "skipped": 0
        }
      },
      "configuration_version": "33tIY2r7JulSXFFdP_vpIGWfgI32fXx3"
    },
    {
      "documentType": "pay_stubs",
      "configuration": "gusto",
      "startPage": 7,
      "endPage": 7,
      "output": {
        "parsedDocument": {
          "employer_name": {
            "type": "string",
            "value": "Delta Airlines"
          },
          "employee_name": {
            "type": "string",
            "value": "Clyde Drexler"
          },
          "employee_address": {
            "value": "1123 Drive street\nAtlanta, GA, 88434",
            "type": "address"
          },
          "pay_date": {
            "source": "Feb 7, 2022",
            "value": "2022-02-07T00:00:00.000Z",
            "type": "date"
          },
          "pay_period_start_date": {
            "source": "Feb 1, 2022",
            "value": "2022-02-01T00:00:00.000Z",
            "type": "date"
          },
          "pay_period_end_date": {
            "source": "Feb 7, 2022",
            "value": "2022-02-07T00:00:00.000Z",
            "type": "date"
          },
          "net_pay": {
            "source": "$2,076.28",
            "value": 2076.28,
            "unit": "$",
            "type": "currency"
          },
          "hours.regular": {
            "source": "40.0",
            "value": 40,
            "type": "number"
          },
          "hours.sick": null,
          "hours.paid_time_off": null,
          "hours.vacation": null,
          "pay_this_period.regular": {
            "source": "$2,980.77",
            "value": 2980.77,
            "unit": "$",
            "type": "currency"
          },
          "pay_this_period.sick": null,
          "pay_this_period.paid_time_off": null,
          "pay_this_period.vacation": null,
          "pay_this_period.gross": {
            "source": "$2,980.77",
            "value": 2980.77,
            "unit": "$",
            "type": "currency"
          },
          "ytd.regular": {
            "source": "$17,288.47",
            "value": 17288.47,
            "unit": "$",
            "type": "currency"
          },
          "ytd.sick": null,
          "ytd.paid_time_off": null,
          "ytd.vacation": {
            "source": "$596.15",
            "value": 596.15,
            "unit": "$",
            "type": "currency"
          },
          "ytd.gross": {
            "source": "$51,476.45",
            "value": 51476.45,
            "unit": "$",
            "type": "currency"
          }
        },
        "configuration": "gusto",
        "validations": [],
        "coverage": 0.6190476190476191,
        "fileMetadata": {
          "info": {
            "modification_date": "2023-11-27T12:43:54.000-07:00"
          }
        },
        "errors": [],
        "needsReview": false,
        "classificationSummary": [
          {
            "configuration": "adp",
            "score": {
              "score": 4,
              "coverage": 0.2,
              "fieldsPresent": 4,
              "penalties": 0
            }
          },
          {
            "configuration": "gusto",
            "score": {
              "score": 13,
              "coverage": 0.6190476190476191,
              "fieldsPresent": 13,
              "penalties": 0
            }
          }
        ],
        "validation_summary": {
          "fields": 21,
          "fields_present": 13,
          "errors": 0,
          "warnings": 0,
          "skipped": 0
        }
      },
      "configuration_version": "Xkjl.ooiPrrjJupUV.iCSgOT2xrgBucZ"
    }
  ],
  "errors": [],
  "page_count": 8,
  "validation_summary": {
    "fields": 81,
    "fields_present": 58,
    "errors": 0,
    "warnings": 0,
    "skipped": 0
  },
  "content_type": "application/pdf",
  "coverage": 0.6849189710824931,
  "batchId": "fbdab6c5-7e17-480a-b2c2-52c207f27df2",
  "charged": 3,
  "version_id": "AlNkFFXFMTYmjZSnmHcyQyOtuKIRIsGf",
  "reviewStatuses": [
    null,
    null,
    null
  ]
}
```

</details>

The saved response is the whole extraction, with `actor` and `download_url` removed.

## Parameter rules

### 1. Neither Doc Type nor Portfolio Doc Types

Expect `HTTP 400`.

```bash
curl -s -w '\nHTTP %{http_code}\n' 'https://api.sensible.so/v0/extract/batch' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer $SENSIBLE_TEST_API_KEY" \
  --data '{
    "documentNames": ["doc1.pdf"]
}'
```

Response on 2026-11-30 (`files/response_neither.txt`):

```text
Missing document type
```

### 2. Both Doc Type and Portfolio Doc Types

Expect `HTTP 400`.

```bash
curl -s -w '\nHTTP %{http_code}\n' 'https://api.sensible.so/v0/extract/batch' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer $SENSIBLE_TEST_API_KEY" \
  --data '{
    "documentNames": ["doc1.pdf"],
    "docType": "1040s",
    "portfolioDocTypes": ["1040s"]
}'
```

Response on 2026-11-30 (`files/response_both.txt`):

```text
Specified document type does not exist
```

### 3. Doc Type alone (control)

Expect `HTTP 200`.

```bash
curl -s -w '\nHTTP %{http_code}\n' 'https://api.sensible.so/v0/extract/batch' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer $SENSIBLE_TEST_API_KEY" \
  --data '{
    "documentNames": ["doc1.pdf"],
    "docType": "1040s"
}'
```

Response on 2026-11-30 (`files/response_doctype_only.json`):

```json
"b28c32ca-81be-4463-987b-532b0e1ab480"
```

### 4. Portfolio Doc Types alone (control)

Expect `HTTP 200`.

```bash
curl -s -w '\nHTTP %{http_code}\n' 'https://api.sensible.so/v0/extract/batch' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer $SENSIBLE_TEST_API_KEY" \
  --data '{
    "documentNames": ["doc1.pdf"],
    "portfolioDocTypes": ["1040s"]
}'
```

Response on 2026-11-30 (`files/response_portfolio_only.json`):

```json
"626199a0-6607-48d5-bb56-3305284f008b"
```

### 5. Segment Documents With on a Doc Type batch

Expect `HTTP 400`.

```bash
curl -s -w '\nHTTP %{http_code}\n' 'https://api.sensible.so/v0/extract/batch' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer $SENSIBLE_TEST_API_KEY" \
  --data '{
    "documentNames": ["doc1.pdf"],
    "docType": "1040s",
    "segmentDocumentsWith": "llm"
}'
```

Response on 2026-11-30 (`files/response_segment_with_doctype.json`):

```json
{
  "message": "This request contains errors",
  "errors": [
    "body must have property portfolioDocTypes when property segmentDocumentsWith is present"
  ]
}
```

### 6. Segment Documents With on a Portfolio Doc Types batch (control)

Expect `HTTP 200`.

```bash
curl -s -w '\nHTTP %{http_code}\n' 'https://api.sensible.so/v0/extract/batch' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer $SENSIBLE_TEST_API_KEY" \
  --data '{
    "documentNames": ["doc1.pdf"],
    "portfolioDocTypes": ["1040s"],
    "segmentDocumentsWith": "llm"
}'
```

Response on 2026-11-30 (`files/response_segment_with_portfolio.json`):

```json
"822132d9-f020-450d-88b8-ade566c3a407"
```
