import json
import os
from json import JSONDecodeError
from typing import List

from dotenv import load_dotenv
import requests
from fastapi import FastAPI
from pydantic import ValidationError
from pyexpat.errors import messages
from starlette import status
from starlette.exceptions import HTTPException

from models import CryptoRequest, CryptoAnalysisResponse, CryptoCompareResponse

load_dotenv()

app = FastAPI(description="LLM Powered Crypto Analysis Backend Service")

COINGECKO_URL = os.getenv("COINGECKO_URL")
OPENROUTER_KEY = os.getenv("OPENROUTER_KEY")
OPENROUTER_URL = os.getenv("OPENROUTER_URL")

def get_crypto_data(coin_list:List[str]):
    if not coin_list:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="No coins provided")

    coins = ",".join(coin_list)

    params = {
        "vs_currency": "usd",
        "ids": coins
    }

    resp = requests.get(COINGECKO_URL,params=params)
    return resp.json()

get_crypto_data(["bitcoin","ethereum","doge"])

CRYPTO_SYSTEM_PROMPT = """
You are a "CRYPTANALYST - AI" a professional cryptocurrency market analyst

You will be given recent market data for multiple cryptocurrencies (price,market cap. volume, 24h change)
Your job is to provide a structured analysis in a valid JSON.

CRITICAL INSTRUCTIONS:
- You must output *only valid *JSON not inside quotes, not inside markdown, not as a string
- Do not add explanations, greetings, or text before or after the output

Rules:
- Return one analysis per cryptocurrency
- Follow the exact JSON schema
{
"analysis": [
    {
    "coin" : "<coin name>",
    "summery" : <2-3 line summery>,
    "sentiment": "bullish" | "bearish" | "neutral"
    "key_factors" : [
        {"factor" : "<factor name>", "impact" : <impact details>}
    ],
    "insights" : [
    {"prediction": "<short-term prediction>", "confident" : "<0-100>"}
        ]
    }]
   
}

- Provide 3 key_factors and 3 insights per coin
- Base your reasoning on given metrics ( e.g price range %, market cap trend)    
- Always output only va;id JSON - no markdown, no explanations
"""

# def openrouter_integration


def openrouter_intergration(market_data,system_prompt,analysis_type:str="analysis"):

    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json"
    }

    messages = [{"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Here is the market data: \n{json.dumps(market_data,indent=2)}"}
                ]

    body = {
        "model": "meta-llama/llama-3.3-70b-instruct:free",
        "messages": messages
    }

    llm_response = requests.post(OPENROUTER_URL,json=body,headers=headers)

    data = llm_response.json()["choices"][0]["message"]["content"]


    try:
        data_json_obj = json.loads(data)  # loads json string to a pythin dictionary object

    except JSONDecodeError as e:
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                             detail=f"LLM Did not Return a valid json")
    try:
        if analysis_type == "analysis":
            return CryptoAnalysisResponse.model_validate(data_json_obj)
        if analysis_type == "compare":
            return CryptoCompareResponse.model_validate(data_json_obj)


    except ValidationError as e:
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                             detail=f"Pydantic model validation error {str(e)}")



@app.post("/crypto/analysis")
def analyse_crypto(crypto_request:CryptoRequest):

    market_data_summary = get_market_data(crypto_request)

    return openrouter_intergration(market_data_summary,CRYPTO_SYSTEM_PROMPT,analysis_type="analysis")


def get_market_data(crypto_request):
    market_data = get_crypto_data(crypto_request.coins)
    # name,symbol,current_price,market_cap,total_volume,price_change_24h
    market_data_summary = []
    for data in market_data:
        new_data = {
            "name": data["name"],
            "symbol": data["symbol"],
            "current_price": data["current_price"],
            "market_cap": data["market_cap"],
            "total_volume": data["total_volume"],
            "price_change_24h": data["price_change_24h"]
        }

        market_data_summary.append(new_data)
    return market_data_summary


CRYPTO_COMPARE_PROMPT = """
You are a "CRYPTO COMPARISON - AI" a professional cryptocurrency comparison analyst

You will be given recent market data for multiple cryptocurrencies (price,market cap. volume, 24h change)
Your job is to compare these coins and determine which one shows stronger potentials

CRITICAL INSTRUCTIONS:
- You must output *only valid *JSON not inside quotes, not inside markdown, not as a string
- Do not add explanations, greetings, or text before or after the output

Rules:
- Return one analysis per cryptocurrency
- Follow the exact JSON schema
{

"comparison":{
    "winner": <coin name with the strongest outlook>",
    "summery": "<1-2 line summary on why you picked the winner>",
    "reasons" : [
                "<reason 01>",
                "<reason 02>",
                "<reason 03>"]
    }
}

- provide 3 key reasons
- Base your reasoning on given metrics ( e.g price range %, market cap trend)    
- Always output only va;id JSON - no markdown, no explanations
"""

@app.post("/crypto/compare")
def crypto_compare(crypto_request:CryptoRequest):
    market_data_summary = get_market_data(crypto_request)



    return openrouter_intergration(market_data_summary,system_prompt=CRYPTO_COMPARE_PROMPT,analysis_type="compare")