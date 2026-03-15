import requests
import json

base_url = "http://localhost:5000"

def run_tests():
    print("--- Testing /register ---")
    try:
        res = requests.post(f"{base_url}/register", json={
            "name": "Test User",
            "email": "testuser@example.com",
            "password": "securepassword123"
        })
        print(f"Status: {res.status_code}")
        print(f"Response: {res.text}")
        
        if res.status_code == 201:
            token = res.json().get('access_token')
        else:
            token = None
    except Exception as e:
        print(f"Error connecting: {e}")
        return

    if not token:
        print("Registration failed or already exists. Trying to login...")
        res = requests.post(f"{base_url}/login", json={
            "email": "testuser@example.com",
            "password": "securepassword123"
        })
        print(f"Login Status: {res.status_code}")
        print(f"Login Response: {res.text}")
        if res.status_code == 200:
             token = res.json().get('access_token')

    if not token:
        print("Failed to get token. Exiting tests.")
        return

    print("\n--- Testing /me ---")
    res = requests.get(f"{base_url}/me", headers={"Authorization": f"Bearer {token}"})
    print(f"Status: {res.status_code}")
    print(f"Response: {res.text}")

    print("\n--- Testing /logout ---")
    res = requests.post(f"{base_url}/logout", headers={"Authorization": f"Bearer {token}"})
    print(f"Status: {res.status_code}")
    print(f"Response: {res.text}")

    print("\n--- Testing /me (After Logout) ---")
    res = requests.get(f"{base_url}/me", headers={"Authorization": f"Bearer {token}"})
    print(f"Status: {res.status_code}")
    print(f"Response: {res.text}")


if __name__ == "__main__":
    run_tests()
