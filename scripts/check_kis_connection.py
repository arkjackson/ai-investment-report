from pathlib import Path

import requests
from dotenv import load_dotenv

from app.collectors.kis.auth import KISAuth

BASE_DIR = Path(__file__).resolve().parents[1]

def main():

    load_dotenv(BASE_DIR / ".env")

    auth = KISAuth()

    print("[1/3] KIS authentication initialized.")

    auth.get_access_token()

    print("[2/3] Access token issued successfully.")

    url = (
        f"{auth.base_url}"
        "/uapi/domestic-stock/v1/quotations/inquire-price"
    )

    headers = auth.get_headers("FHKST01010100")

    params = {
        "FID_COND_MRKT_DIV_CODE": "UN",
        "FID_INPUT_ISCD": "005930"
    }

    response = requests.get(
        url,
        headers=headers,
        params=params,
        timeout=10
    )

    response.raise_for_status()

    data = response.json()

    if data.get("rt_cd") != "0":
        raise RuntimeError(
            f"KIS API error: "
            f"{data.get('msg_cd')} - "
            f"{data.get('msg1')}"
        )

    output = data["output"]

    print("[3/3] Stock price retrieved successfully.")

    print("\n--- Samsung Electronics ---")
    print(f"Stock code: 005930")
    print(f"Current price: {output['stck_prpr']}")
    print(f"Price change: {output['prdy_vrss']}")
    print(f"Change rate: {output['prdy_ctrt']}%")
    print(f"Volume: {output['acml_vol']}")

if __name__ == "__main__":
    main()