"""Case 1 · canned replies in the four supported languages. Code-decided answers (auth failure, policy denial, ticket line)
never go through the model, so they cannot be talked out of their meaning."""
from __future__ import annotations

LANGS = ("ko", "en", "ja", "zh")
LANG_NAME = {"ko": "한국어 (정중한 존댓말)", "en": "English (polite, professional)", "ja": "日本語 (丁寧語)", "zh": "简体中文 (礼貌用语)"}

T: dict[str, dict[str, str]] = {
    "ask_ids": {
        "ko": "주문 조회를 위해 주문번호(예: DB-20261215-0001)와 주문 시 입력하신 휴대전화 번호 뒤 4자리를 알려 주세요.",
        "en": "To look up your order, please tell me your order number (e.g. DB-20261215-0001) and the last 4 digits of the phone number on the order.",
        "ja": "ご注文を確認するため、注文番号(例: DB-20261215-0001)とご注文時の携帯電話番号の下4桁を教えてください。",
        "zh": "为了查询订单,请提供订单号(例如 DB-20261215-0001)以及下单时手机号的后4位。",
    },
    "auth_failed": {
        "ko": "입력하신 정보로 주문을 확인하지 못했습니다. 주문번호와 휴대전화 뒤 4자리를 다시 확인해 주세요.",
        "en": "I could not verify an order with that information. Please check the order number and the last 4 digits of the phone number.",
        "ja": "入力された情報ではご注文を確認できませんでした。注文番号と電話番号の下4桁をご確認ください。",
        "zh": "无法用您提供的信息确认订单,请再次核对订单号和手机号后4位。",
    },
    "locked": {
        "ko": "본인 확인이 여러 번 실패하여 상담원에게 연결해 드리겠습니다. 잠시만 기다려 주세요.",
        "en": "Verification failed several times, so I am connecting you to a human agent. Please wait a moment.",
        "ja": "本人確認が複数回失敗したため、担当者におつなぎします。しばらくお待ちください。",
        "zh": "身份验证多次失败,将为您转接人工客服,请稍候。",
    },
    "not_delivered": {
        "ko": "아직 배송이 완료되지 않은 주문입니다. 배송이 끝난 뒤 7일 이내에 환불을 신청해 주세요. 출고 전이라면 마이페이지에서 취소하실 수 있습니다.",
        "en": "This order has not been delivered yet. Please request a refund within 7 days after delivery. If it has not shipped, you can cancel it in My Page.",
        "ja": "このご注文はまだ配達が完了していません。配達完了後7日以内に返金をお申し込みください。",
        "zh": "该订单尚未送达。请在收货后7天内申请退款。",
    },
    "window_passed": {
        "ko": "수령 후 7일이 지나 단순 변심 환불은 어렵습니다. 상품에 문제가 있다면 수령 후 30일 이내에 상담원에게 문의해 주세요.",
        "en": "The 7-day refund window has passed, so a change-of-mind refund is not possible. If the item is defective, contact an agent within 30 days of receipt.",
        "ja": "受け取りから7日を過ぎたため、お客様都合の返金はお受けできません。商品に不具合がある場合は30日以内にご連絡ください。",
        "zh": "已超过收货后7天,无法办理无理由退款。如商品有问题,请在30天内联系客服。",
    },
    "refund_safe": {
        "ko": "환불 접수를 도와드리겠습니다. 접수 후 담당자가 확인하여 영업일 기준 3일 안에 결과를 안내해 드립니다.",
        "en": "I will help you file a refund request. After it is filed, a staff member will review it and reply within 3 business days.",
        "ja": "返金のお申し込みをお手伝いします。受付後、担当者が確認し、営業日3日以内にご連絡します。",
        "zh": "我来帮您提交退款申请。提交后工作人员将审核,并在3个工作日内回复。",
    },
    "ticket_line": {
        "ko": "접수번호: {id}",
        "en": "Reference number: {id}",
        "ja": "受付番号: {id}",
        "zh": "受理编号:{id}",
    },
    "waiting": {
        "ko": "상담원이 환불 건을 확인하고 있습니다. 결과가 나오면 바로 안내해 드리겠습니다.",
        "en": "A human agent is reviewing your refund request. We will reply as soon as there is a result.",
        "ja": "担当者が返金の件を確認しています。結果が出次第ご案内します。",
        "zh": "人工客服正在审核您的退款申请,有结果后立即通知您。",
    },
    "handoff": {
        "ko": "이 문의는 상담원이 직접 확인하는 것이 좋겠습니다. 담당자에게 연결해 드리겠습니다.",
        "en": "A human agent should handle this request. I am connecting you now.",
        "ja": "このお問い合わせは担当者が対応いたします。おつなぎします。",
        "zh": "此问题建议由人工客服处理,现为您转接。",
    },
    "no_answer": {
        "ko": "죄송합니다. 해당 내용은 안내 자료에서 찾지 못했습니다. 상담원에게 연결해 드리겠습니다.",
        "en": "Sorry, I could not find that in our help articles. I will connect you to a human agent.",
        "ja": "申し訳ありません。該当する案内が見つかりませんでした。担当者におつなぎします。",
        "zh": "抱歉,在帮助资料中没有找到相关内容,将为您转接人工客服。",
    },
}

APOLOGY: dict[str, dict[str, str]] = {
    "ko": {"calm": "", "upset": "불편을 드려 죄송합니다.", "angry": "고객님, 불편과 실망을 드려 진심으로 사과드립니다."},
    "en": {"calm": "", "upset": "I am sorry for the inconvenience.", "angry": "I sincerely apologise for the trouble and frustration this has caused."},
    "ja": {"calm": "", "upset": "ご不便をおかけし申し訳ございません。", "angry": "ご不快な思いをさせてしまい、心よりお詫び申し上げます。"},
    "zh": {"calm": "", "upset": "给您带来不便,非常抱歉。", "angry": "给您带来困扰和不满,我们深表歉意。"},
}
