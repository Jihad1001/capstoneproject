import streamlit as st
import requests

st.set_page_config(page_title="Sohoj Jibon AI", page_icon="🌾", layout="wide")

BACKEND_URL = "http://127.0.0.1:8000/api/v1/agent/process"

st.title("🌾 Sohoj Jibon AI — Evidence-Aware Multimodal Agent")
st.subheader("আপনার প্রশ্ন লিখে বা সার্ভিস নির্বাচন করে তথ্য জানুন")

domain = st.sidebar.radio(
    "একটি ডোমেইন বেছে নিন:",
    ["Agriculture (কৃষি)", "Health (স্বাস্থ্য)", "Transport (পরিবহন)"]
)

def query_backend(user_prompt, domain_name, action_type):
    payload = {
        "user_id": "user_001",
        "domain": domain_name,
        "intent": action_type,
        "query": user_prompt
    }
    try:
        response = requests.post(BACKEND_URL, json=payload, timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"Server Error Code: {response.status_code}"}
    except Exception as e:
        return {"error": f"Backend Server-এ কানেক্ট করা যাচ্ছে না: {str(e)}"}

if "Agriculture" in domain:
    st.header("🚜 কৃষি ডোমেইন")
    service = st.selectbox("কী সেবা পেতে চান?", ["মজুরি খোঁজা (Wage Rate)", "ফসলের সর্বোচ্চ দামের বাজার (High Price Markets)"])
    if service == "মজুরি খোঁজা (Wage Rate)":
        district = st.text_input("আপনার জেলা লিখুন:", placeholder="যেমন: বগুড়া")
        if st.button("মজুরি দেখুন"):
            if district:
                result = query_backend(f"{district} জেলার কৃষিশ্রমিকের মজুরি কত?", "agriculture", "wage_search")
                st.json(result)
            else:
                st.warning("অনুগ্রহ করে জেলার নাম লিখুন।")
    elif service == "ফসলের সর্বোচ্চ দামের বাজার (High Price Markets)":
        crop_name = st.text_input("ফসলের নাম লিখুন:", placeholder="যেমন: আমন ধান")
        if st.button("বাজারদর যাচাই করুন"):
            if crop_name:
                result = query_backend(f"{crop_name} কোথায় সবচেয়ে বেশি দামে বিক্রি করা সম্ভব?", "agriculture", "market_price")
                st.json(result)
            else:
                st.warning("অনুগ্রহ করে ফসলের নাম লিখুন।")

elif "Health" in domain:
    st.header("🩺 স্বাস্থ্য ডোমেইন")
    health_service = st.selectbox("কী সেবা চান?", ["রোগ অনুযায়ী ডাক্তার ও বিশেষজ্ঞ নির্দেশিকা", "ওষুধের তালিকা ও সরকারি দাম"])
    user_query = st.text_area("আপনার সমস্যা বা ওষুধের নাম লিখুন:")
    if st.button("তথ্য অনুসন্ধান করুন"):
        if user_query:
            result = query_backend(user_query, "health", health_service)
            st.json(result)
        else:
            st.warning("অনুগ্রহ করে তথ্য লিখুন।")

elif "Transport" in domain:
    st.header("🚌 পরিবহন ডোমেইন")
    transport_service = st.selectbox("কী সেবা চান?", ["রুট ও যাতায়াত নির্দেশিকা", "ভাড়া ক্যালকুলেটর", "যাত্রী হয়রানি ও জরুরি হেল্পলাইন"])
    route_input = st.text_input("কোথা থেকে কোথায় যেতে চান?:")
    if st.button("রুট ও ভাড়া দেখুন"):
        if route_input:
            result = query_backend(route_input, "transport", transport_service)
            st.json(result)
        else:
            st.warning("রুট লিখুন।")