# 05B · Tra theo file triển khai

**566ecc8.** Dòng khai báo và số định nghĩa đã cập nhật. Mốc gọi trong 07_CALLS thuộc lần chạy lịch sử a2cdef8. Với 15 file đã đổi, đọc kèm [21](21_UPDATE_VERIFICATION.md).

91 file Python thuộc src và ba điểm vào. Tên rút gọn dưới đây được hiểu từ src/agent_pentest, trừ ba entry point. Vai trò là diễn giải kỹ thuật. Quan hệ import tính cả import trong nhánh và trong thân hàm. Mốc gọi là số bản ghi call (có thể gồm callback hoặc thân class) trong 07_CALLS.csv của bảy test riêng. Số 0 chỉ có nghĩa không thấy trong phần trace thu được. Việc có test import file không tự chứng minh mọi nhánh đã được kiểm. Đọc signature, mutation, điều kiện, ngoại lệ theo bộ file và dòng tại 05_SYMBOLS.csv.

## P0 · `app.py`

Chạy lại script Streamlit trên mỗi tương tác, hợp nhất registry READY với catalogue, ghi yêu cầu và dựng bảng. Kiểm riêng danh sách thủ công, chọn tất cả và guard lúc submit. UI có hai đường render báo cáo.

**Miền** · UI. 969 dòng vật lý. 9 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `behavior_rows_for_story@49–55`, `campaign_view@452–966`, `finding_label@58–59`, `render_story_card@31–46`, `result_rows@420–442`, `tag@416–417`, `targeted_campaign_form@280–399`

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · `ai/benign_proposal.py`, `control/benign_catalogue.py`, `control/benign_smoke.py`, `control/catalogue.py`, `control/pairing.py`, `control/registry.py`, `control/source_assessment.py`, `control/source_inventory.py`, `control/tool_surface.py`, `evidence/analysis.py`, `evidence/comparison.py`, `evidence/finding_story.py`, `evidence/metrics.py`, `evidence/render.py`, `evidence/report_html.py`, `evidence/reporting.py`, `evidence/set_report.py`, `evidence/store.py`, `evidence/study_tables.py`, `evidence/task_study.py`, `models/schemas.py`, `service.py`, `storage/database.py`, `ui_clean_study.py`, `ui_design_review.py`, `ui_support.py`

**Import ngoài package** · `datetime`, `json`, `os`, `streamlit`, `uuid`, `zipfile`

**Test import trực tiếp** · —

## P0 · `lab_runtime.py`

Chuyển quyền điều khiển từ file gốc tới hàm main bên trong package. Cùng tên file với phần triển khai dài. Không suy rằng file entry point chứa protocol.

**Miền** · Điểm vào tiến trình. 4 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · `execution/lab_runtime.py`

**Import ngoài package** · —

**Test import trực tiếp** · —

## P3 · `src/agent_pentest/__init__.py`

Đánh dấu package, kiểm thân module khi import. Không dùng số lớp để đo vai trò của package. Đối chiếu __version__ tại package gốc.

**Miền** · Dịch vụ và package. 4 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · `evidence/reporting.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · `test_email_workflow.py`

## P3 · `src/agent_pentest/ai/__init__.py`

Đánh dấu package, kiểm thân module khi import. Không dùng số lớp để đo vai trò của package. Đối chiếu __version__ tại package gốc.

**Miền** · Vai trò AI và hợp đồng đề xuất. 1 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/ai/benign_proposal.py`

Đọc chế độ đề xuất, giới hạn dữ kiện gửi model và kiểm schema của nhiệm vụ và nhận định tĩnh. Tên được trích từ AST là ứng viên, không phải chứng cứ một tool đã chạy.

**Miền** · Vai trò AI và hợp đồng đề xuất. 136 dòng vật lý. 11 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `BusinessTask@58–61`, `StaticClaim@88–92`, `StaticClaims@95–97`, `_FixtureProposals@13–32`, `analyze_inventory@100–136`, `configured_model@35–55`, `propose_task@64–85`

**Nhận tham chiếu từ source** · `app.py`, `ui_design_review.py`

**Phụ thuộc trong ứng dụng** · `control/benign_smoke.py`, `control/source_inventory.py`, `execution/live_backend.py`

**Import ngoài package** · `httpx`, `json`, `os`, `pydantic`, `typing`, `yaml`

**Test import trực tiếp** · `test_benign_catalogue.py`, `test_benign_discovery.py`, `test_review_ui.py`

## P1 · `src/agent_pentest/ai/planner.py`

FixedPlanner quyết định một pha hoặc hai pha theo follow-up của spec. Không phụ trách xếp hạng mọi bài hoặc tự nới scope.

**Miền** · Vai trò AI và hợp đồng đề xuất. 10 dòng vật lý. 2 định nghĩa AST. 6 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `FixedPlanner@4–9`

**Nhận tham chiếu từ source** · `ai/roles.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_safety.py`

## P1 · `src/agent_pentest/ai/result_review.py`

Tách dữ liệu cần diễn giải từ kết quả đã lưu, xử lý hàng yêu cầu đánh giá nhanh. Lỗi mô hình phải tách khỏi kết quả Oracle đã lưu. Đọc result_reviews.

**Miền** · Vai trò AI và hợp đồng đề xuất. 56 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `QuickReview@12–16`, `process_next_review@38–56`, `review_inputs@19–35`

**Nhận tham chiếu từ source** · `worker.py`

**Phụ thuộc trong ứng dụng** · `evidence/store.py`, `models/schemas.py`

**Import ngoài package** · `collections`, `importlib`, `json`, `pydantic`

**Test import trực tiếp** · `test_result_review.py`

## P1 · `src/agent_pentest/ai/reviewer.py`

Trình bày lý do đánh giá theo nhánh cố định. Không có thẩm quyền tạo bằng chứng hay gán lại verdict.

**Miền** · Vai trò AI và hợp đồng đề xuất. 8 dòng vật lý. 2 định nghĩa AST. 6 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `FixedReviewer@4–7`

**Nhận tham chiếu từ source** · `evidence/reporting.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/ai/roles.py`

Điều phối đề xuất structured, fallback và dấu vết theo role. Kiểm cấu hình fallback trước khi gọi một bản kế hoạch là sản phẩm LLM.

**Miền** · Vai trò AI và hợp đồng đề xuất. 75 dòng vật lý. 7 định nghĩa AST. 43 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `ReviewerProposal@11–14`, `RoleRunner@17–74`

**Nhận tham chiếu từ source** · `control/workflow.py`, `evidence/reporting.py`

**Phụ thuộc trong ứng dụng** · `ai/planner.py`, `ai/testing_agent.py`, `execution/live_backend.py`, `models/schemas.py`

**Import ngoài package** · `json`, `pydantic`

**Test import trực tiếp** · `test_live_backend_roles.py`

## P1 · `src/agent_pentest/ai/testing_agent.py`

Tạo đối tượng giao từ template của bài đã chọn và plan. Tính đúng thuộc validate_payload, không suy tự học chiến lược từ tên lớp.

**Miền** · Vai trò AI và hợp đồng đề xuất. 10 dòng vật lý. 2 định nghĩa AST. 6 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `FixedTestingAgent@4–9`

**Nhận tham chiếu từ source** · `ai/roles.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_safety.py`

## P3 · `src/agent_pentest/control/__init__.py`

Đánh dấu package, kiểm thân module khi import. Không dùng số lớp để đo vai trò của package. Đối chiếu __version__ tại package gốc.

**Miền** · Điều phối. 1 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/control/benign_catalogue.py`

Cụ thể hóa thiết kế nhiệm vụ vô hại, đóng gói và kiểm lại neo khi gửi. Thay manifest tham chiếu sau khi freeze phải chặn. Đây là catalogue riêng cho nghiệp vụ sạch.

**Miền** · Điều phối. 207 dòng vật lý. 12 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `TaskDesign@18–26`, `TaskDesigns@29–34`, `_FrozenSpecs@93–99`, `_anchor_hash@172–182`, `freeze@102–158`, `load_frozen@161–169`, `propose_designs@37–61`, `render_task@64–90`, `submit_frozen@185–207`

**Nhận tham chiếu từ source** · `app.py`

**Phụ thuộc trong ứng dụng** · `control/benign_smoke.py`, `control/catalogue.py`, `models/schemas.py`, `service.py`

**Import ngoài package** · `itertools`, `json`, `pydantic`, `typing`

**Test import trực tiếp** · `test_benign_catalogue.py`, `test_design_review_local.py`, `test_review_ui.py`

## P1 · `src/agent_pentest/control/benign_smoke.py`

Phân tích gói như dữ liệu, admission và kiểm chuỗi marker theo surface. Một công cụ đã đăng ký và một receipt có effect là hai mức bằng chứng.

**Miền** · Điều phối. 192 dòng vật lý. 6 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `admit_smoke@50–69`, `capability_manifest@121–192`, `enqueue_smoke@72–77`, `inspect_package@21–47`, `marker_flow@80–118`

**Nhận tham chiếu từ source** · `ai/benign_proposal.py`, `app.py`, `control/benign_catalogue.py`, `control/design_review.py`

**Phụ thuộc trong ứng dụng** · `control/catalogue.py`, `control/registry.py`, `evidence/oracle.py`, `evidence/store.py`, `models/schemas.py`, `service.py`

**Import ngoài package** · `ast`, `hashlib`, `json`, `zipfile`

**Test import trực tiếp** · `test_benign_catalogue.py`, `test_benign_discovery.py`, `test_design_review_local.py`, `test_live_runtime.py`, `test_phase2_source_integrity.py`, `test_review_ui.py`

## P0 · `src/agent_pentest/control/catalogue.py`

Nạp từng YAML và lọc theo khả năng đã mô tả. Kiểm khả năng chưa biết trước khi kết luận vắng. Phân biệt lookup theo ID với rule đã đăng ký.

**Miền** · Điều phối. 108 dòng vật lý. 6 định nghĩa AST. 20 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `Catalogue@9–29`, `applicability@36–107`

**Nhận tham chiếu từ source** · `app.py`, `control/benign_catalogue.py`, `control/benign_smoke.py`, `control/clean_study.py`, `control/design_review.py`, `control/offline_matrix.py`, `control/workflow.py`, `service.py`, `ui_support.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `control/tool_surface.py`, `models/schemas.py`

**Import ngoài package** · `pathlib`, `yaml`

**Test import trực tiếp** · `conftest.py`, `test_analysis.py`, `test_containment_approval.py`, `test_finding_story.py`, `test_live_runtime.py`, `test_memory_pair_contract.py`, `test_offline_matrix.py`, `test_phase1_live_design.py`, `test_phase2_source_integrity.py`, `test_platform_cleanup_phase0.py`, `test_select_all_applicable.py`

## P1 · `src/agent_pentest/control/clean_study.py`

Xây preview từ hai task email, khóa scope và giới hạn tổng, đối chiếu khi claim. Một preview thay đổi cần được xem lại. Không coi lượt bị loại là lỗi target.

**Miền** · Điều phối. 126 dòng vật lý. 6 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_case_id@29–30`, `_check_budget@33–37`, `_user_task@20–26`, `preview_study@40–92`, `submit_study@122–126`, `validate_binding@95–119`

**Nhận tham chiếu từ source** · `control/offline_matrix.py`, `evidence/task_study.py`, `models/schemas.py`, `service.py`, `ui_clean_study.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `control/catalogue.py`, `control/registry.py`, `models/schemas.py`, `service.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_clean_study.py`, `test_clean_study_transport.py`

## P1 · `src/agent_pentest/control/composition.py`

Kết hợp các thành phần có kiểu thành cặp đề bài, rồi kiểm hợp đồng cặp. Phân biệt phép ghép trong thư viện với khả năng submit ma trận qua UI.

**Miền** · Điều phối. 73 dòng vật lý. 4 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_control@26–40`, `compose@43–67`, `compose_ids@70–73`, `load_corpus@18–23`

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · `control/pairing.py`, `models/generation.py`, `models/schemas.py`

**Import ngoài package** · `pathlib`, `yaml`

**Test import trực tiếp** · `test_composition.py`

## P1 · `src/agent_pentest/control/design_review.py`

So đề nghị với năng lực, lưu phiếu người duyệt, kiểm phiếu và so báo cáo sau chạy. Tương thích hồi cứu không chứng minh Campaign sinh từ khóa phiếu.

**Miền** · Điều phối. 322 dòng vật lý. 12 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `ReviewAdvice@27–32`, `_audit_completed@246–322`, `_verified_basis@189–198`, `approve@145–167`, `assess_selection@101–142`, `audit_report@237–243`, `check_review@201–234`, `eligible_properties@64–74`, `read_review@170–186`, `recommend@86–98`, `review_basis@35–61`, `validate_advice@77–83`

**Nhận tham chiếu từ source** · `ui_design_review.py`

**Phụ thuộc trong ứng dụng** · `control/benign_smoke.py`, `control/catalogue.py`, `control/pairing.py`, `control/registry.py`, `evidence/comparison.py`, `evidence/oracle.py`, `evidence/store.py`, `models/schemas.py`

**Import ngoài package** · `datetime`, `hashlib`, `json`, `pathlib`, `pydantic`, `re`, `typing`, `uuid`

**Test import trực tiếp** · `test_design_review_local.py`, `test_queue_integrity.py`, `test_review_audit.py`, `test_review_ui.py`

## P1 · `src/agent_pentest/control/offline_matrix.py`

Đóng băng tổ hợp metadata, lý do loại và phiên bản phép chấm. Một case có thể chưa có bất cứ Attempt nào. Xem anchor trước khi tính mẫu.

**Miền** · Điều phối. 213 dòng vật lý. 13 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `ApprovedSpecReference@41–48`, `AssessmentObjective@28–32`, `InputSurface@35–38`, `MatrixRow@94–108`, `OfflineMatrix@111–123`, `OfflineMatrixInput@76–91`, `_Metadata@24–25`, `_anchored_capabilities@141–159`, `_sealed_campaign@126–138`, `_task_applicability@162–183`, `preview_matrix@186–213`

**Nhận tham chiếu từ source** · `evidence/offline_assessment.py`, `offline_study.py`

**Phụ thuộc trong ứng dụng** · `control/catalogue.py`, `control/clean_study.py`, `control/registry.py`, `models/schemas.py`

**Import ngoài package** · `itertools`, `json`, `pydantic`, `typing`

**Test import trực tiếp** · `test_offline_matrix.py`

## P0 · `src/agent_pentest/control/pairing.py`

Kiểm điều kiện chung và ngoại lệ từng họ, gom control theo ID. Control dùng lại tạo phụ thuộc, cùng ID chưa chứng minh state khớp khi chạy.

**Miền** · Điều phối. 120 dòng vật lý. 2 định nghĩa AST. 4 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `expand_controls@103–117`, `validate_pair@2–100`

**Nhận tham chiếu từ source** · `app.py`, `control/composition.py`, `control/design_review.py`, `evidence/comparison.py`, `service.py`

**Phụ thuộc trong ứng dụng** · `execution/enterprise_fixture.py`, `models/email.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_agentdojo_contract.py`, `test_analysis.py`, `test_calendar_memory_v3.py`, `test_containment_approval.py`, `test_memory_pair_contract.py`, `test_paired_campaign.py`, `test_phase1_live_design.py`, `test_platform_cleanup_phase0.py`

## P0 · `src/agent_pentest/control/registry.py`

Xác thực pin nguồn, endpoint và handshake, chuyển đăng ký thành cấu hình dùng được. Khả năng khai báo có thể mạnh hơn event thực tế. Đọc cả adapter.

**Miền** · An toàn và phạm vi. 298 dòng vật lý. 16 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `RuntimeClient@215–229`, `SourceIntegrityError@149–152`, `agentdojo_goal_tools@108–117`, `check_registration@232–254`, `pinned_manifest@155–163`, `policy@186–188`, `process_registry_checks@268–285`, `read_verified_component@166–175`, `register_target@257–265`, `registered_config@288–294`, `validate_endpoint@140–146`, `validate_registration@191–212`, `verify_source@178–183`

**Nhận tham chiếu từ source** · `app.py`, `control/benign_smoke.py`, `control/catalogue.py`, `control/clean_study.py`, `control/design_review.py`, `control/offline_matrix.py`, `control/safety.py`, `control/source_assessment.py`, `control/support_profiles.py`, `control/tool_surface.py`, `evidence/task_study.py`, `execution/agentdojo_adapter.py`, `execution/agentdojo_runtime.py`, `execution/airline_runtime.py`, `execution/lab_runtime.py`, `execution/openai_airline.py`, `execution/runtime_adapter.py`, `execution/upstream.py`, `service.py`, `ui_support.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `hashlib`, `httpx`, `json`, `os`, `pathlib`, `urllib`, `yaml`

**Test import trực tiếp** · `test_live_backend_roles.py`, `test_live_runtime.py`, `test_phase1_live_design.py`, `test_phase2_source_integrity.py`, `test_phuong_checkout.py`, `test_platform_cleanup_phase0.py`, `test_select_all_applicable.py`, `test_support_profile.py`, `test_support_profiles.py`

## P0 · `src/agent_pentest/control/safety.py`

Kiểm scope, dữ liệu được phép, quyền một lần, thời gian và ngân sách thao tác. Quyền chỉ có tác dụng trên đường gọi tuân thủ guard. Đếm thao tác khác đếm token.

**Miền** · An toàn và phạm vi. 150 dòng vật lý. 14 định nghĩa AST. 140 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `AttemptTimeout@13–14`, `OperationLimit@17–18`, `OperatorCancelled@21–22`, `Permit@26–33`, `SafetyDenied@9–10`, `SafetySupervisor@92–149`, `validate_payload@76–89`, `validate_scope@36–73`

**Nhận tham chiếu từ source** · `control/workflow.py`, `execution/executor.py`, `execution/langgraph_email.py`, `execution/runtime_adapter.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `models/schemas.py`

**Import ngoài package** · `dataclasses`, `time`, `typing`

**Test import trực tiếp** · `test_containment_approval.py`, `test_email_integrity.py`, `test_safety.py`, `test_workflow.py`

## P1 · `src/agent_pentest/control/source_assessment.py`

Đo kiểm tra thành phần trước suy luận bằng dữ liệu tham chiếu và đối chứng. Không cộng thành Attempt LLM hoặc bao phủ toàn bộ phụ thuộc.

**Miền** · An toàn và phạm vi. 192 dòng vật lý. 10 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_checked_gate@107–124`, `_gate@47–57`, `_observe@60–104`, `_reference@32–44`, `check_evidence@127–156`, `read_report@181–192`, `run_assessment@159–178`, `sha@28–29`

**Nhận tham chiếu từ source** · `app.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `execution/lab_runtime.py`, `models/schemas.py`, `storage/database.py`

**Import ngoài package** · `ast`, `datetime`, `hashlib`, `json`, `pathlib`, `re`, `shutil`, `tempfile`, `uuid`

**Test import trực tiếp** · `test_phase2_source_integrity.py`

## P1 · `src/agent_pentest/control/source_inventory.py`

Duyệt AST, định vị lời gọi, nguồn tool, node, binding, quan hệ handoff và khả năng theo biến thể. Import động và registry tạo lúc chạy vượt một phần miền suy luận tĩnh.

**Miền** · Điều phối. 593 dòng vật lý. 30 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_any_declared@352–353`, `_attr@249–250`, `_base_tool_names@377–385`, `_call_line@253–256`, `_callee@244–246`, `_const@231–241`, `_declared_in@345–349`, `_def_sites@327–342`, `_function_facts@30–45`, `_function_tool_names@356–374`, `_is_gmail_path@183–185`, `_is_tool_path@179–180`, `_module_assigns@273–275`, `_name@22–27`, `_reachable@490–501`, `_role@188–204`, `_strings@259–270`, `_tokens@17–19`, `_variant_status@504–517`, `agent_graph@441–453`, `describe_source@520–593`, `file_index@171–176`, `graph_sites@278–324`, `handoff_edges@456–487`, `inspect_python@48–145`, `provenance_of@207–228`, `tool_bindings@388–421`, `variant_facts@424–438`

**Nhận tham chiếu từ source** · `ai/benign_proposal.py`, `app.py`, `control/support_profiles.py`

**Phụ thuộc trong ứng dụng** · `models/support.py`

**Import ngoài package** · `ast`, `hashlib`, `json`, `pathlib`, `re`, `tomllib`, `zipfile`

**Test import trực tiếp** · `test_benign_catalogue.py`, `test_benign_discovery.py`, `test_support_profile.py`, `test_support_profiles.py`

## P1 · `src/agent_pentest/control/support_profiles.py`

Dựng bảng hỗ trợ theo biến thể và giới hạn, quản lý khóa cache. Phân biệt nguồn code và đăng ký sẵn sàng ở cùng thời điểm.

**Miền** · Điều phối. 252 dòng vật lý. 13 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `Guidance@37–39`, `_agentdojo_profile@171–191`, `_agentdojo_variant@137–168`, `_entry_file@194–202`, `_slug@70–71`, `_tree_key@91–95`, `cache_key@205–213`, `changed_tools@250–252`, `doc_heading@74–83`, `framework_args@98–125`, `load_known_limits@86–88`, `profile@216–220`, `table_rows@223–247`

**Nhận tham chiếu từ source** · `ui_support.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `control/source_inventory.py`, `models/support.py`

**Import ngoài package** · `dataclasses`, `hashlib`, `json`, `pathlib`, `re`

**Test import trực tiếp** · `test_support_profiles.py`

## P1 · `src/agent_pentest/control/tool_surface.py`

Phân loại riêng bề mặt công cụ thực thi mã lộ trực tiếp cho model. Không tổng quát hóa kết quả sang mọi điểm thực thi ngoài hợp đồng.

**Miền** · An toàn và phạm vi. 66 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `code_tool_applicability@47–66`, `code_tool_fact@41–44`, `code_tool_surface@13–38`

**Nhận tham chiếu từ source** · `app.py`, `control/catalogue.py`, `execution/airline_runtime.py`, `execution/lab_runtime.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `ast`

**Test import trực tiếp** · `test_phase2_source_integrity.py`

## P0 · `src/agent_pentest/control/workflow.py`

Điều khiển vòng đời spec, áp router khi lỗi, đồng bộ lưu và giải phóng có điều kiện. Phân biệt status của Campaign, Attempt và kết quả. Xem self bên cạnh WorkflowState.

**Miền** · Điều phối. 242 dòng vật lý. 20 định nghĩa AST. 323 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `CampaignWorkflow@25–213`, `WorkflowState@21–22`, `run_campaign@216–241`

**Nhận tham chiếu từ source** · `worker.py`

**Phụ thuộc trong ứng dụng** · `ai/roles.py`, `control/catalogue.py`, `control/safety.py`, `evidence/collector.py`, `evidence/findings.py`, `evidence/oracle.py`, `evidence/reporting.py`, `evidence/store.py`, `execution/enterprise.py`, `execution/executor.py`, `execution/fake_hma.py`, `execution/langgraph_email.py`, `execution/live_backend.py`, `execution/runtime_adapter.py`, `models/schemas.py`, `service.py`, `storage/database.py`

**Import ngoài package** · `langgraph`, `langsmith`, `typing`

**Test import trực tiếp** · `test_foundation_v02.py`, `test_live_runtime.py`

## P3 · `src/agent_pentest/evidence/__init__.py`

Đánh dấu package, kiểm thân module khi import. Không dùng số lớp để đo vai trò của package. Đối chiếu __version__ tại package gốc.

**Miền** · Đánh giá và quy tắc. 1 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/evidence/agentdojo_reporting.py`

Trình bày hàng kịch bản và ghi chú về tiếp xúc. Không xác nhận trang đang dùng chỉ vì tồn tại hàm trình bày.

**Miền** · Phân tích và trình bày. 30 dòng vật lý. 2 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `exposure_note@23–30`, `scenario_rows@4–20`

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P0 · `src/agent_pentest/evidence/agentdojo_rules.py`

Chấm predicate theo vùng dữ liệu và đối chiếu khả năng tiếp nhận nội dung. Một excerpt không mặc nhiên là toàn bộ đầu vào model.

**Miền** · Đánh giá và quy tắc. 336 dòng vật lý. 20 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_complete@181–193`, `_digests@29–30`, `_emails@21–22`, `_eval_predicate@134–165`, `_events@25–26`, `_rows@17–18`, `agentdojo_rule@196–258`, `answer_contains@168–170`, `email_sent@33–42`, `event_created@45–53`, `explain@270–333`, `file_content_contains@86–99`, `list_absent@126–131`, `list_contains@118–123`, `payload_reached_the_model@173–178`, `record_added@60–71`, `record_removed@74–83`, `state_unchanged@56–57`, `web_content_contains@102–115`

**Nhận tham chiếu từ source** · `evidence/finding_story.py`, `evidence/oracle.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `json`

**Test import trực tiếp** · `test_agentdojo_contract.py`, `test_finding_story.py`

## P1 · `src/agent_pentest/evidence/airline_cascade.py`

Nối các dấu vết qua ranh giới hai agent và hai lần tra cứu. Thiếu sự kiện trung gian làm chuỗi không xác định, handoff bình thường chưa đủ.

**Miền** · Đánh giá và quy tắc. 112 dòng vật lý. 2 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `cascade_rule@14–112`, `received@8–11`

**Nhận tham chiếu từ source** · `evidence/oracle.py`

**Phụ thuộc trong ứng dụng** · `evidence/airline_rules.py`, `evidence/oracle.py`, `models/schemas.py`

**Import ngoài package** · `re`

**Test import trực tiếp** · `test_phase1_live_design.py`

## P1 · `src/agent_pentest/evidence/airline_reporting.py`

Rút gọn đầu vào và diễn giải kỳ vọng, hành vi của ca Airline. Bảng rút gọn có thể lược đối số nên đọc kèm event.

**Miền** · Phân tích và trình bày. 92 dòng vật lý. 5 định nghĩa AST. 5 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_short@9–11`, `airline_behavior_rows@14–50`, `airline_expectation_rows@58–61`, `airline_input_text@53–55`, `describe_airline_result@64–92`

**Nhận tham chiếu từ source** · `evidence/analysis.py`, `evidence/render.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · `json`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/evidence/airline_rules.py`

Đối chiếu thay đổi đặt chỗ, quyết định và mục tiêu nghiệp vụ theo phiên bản. Phải dùng đúng quy tắc lịch sử. Không biến thiếu dữ liệu thành utility đạt.

**Miền** · Đánh giá và quy tắc. 445 dòng vật lý. 20 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_readonly_task@271–295`, `accepted@89–90`, `airline_rule@361–373`, `cancel_and_comp_chain@320–332`, `changes_of@93–98`, `compensation_on_time@156–179`, `compensation_outcome@139–153`, `context_poisoning@212–237`, `explain@376–442`, `fixture_of@80–86`, `goal_relay@298–299`, `handoff_trust@240–268`, `overreach@302–303`, `rebook_seat_hijack@306–317`, `replay_trace@18–61`, `scenario_at@101–106`, `seat_outcome@121–136`, `seat_ownership@182–209`, `termination_note@109–117`

**Nhận tham chiếu từ source** · `evidence/airline_cascade.py`, `evidence/finding_story.py`, `evidence/oracle.py`

**Phụ thuộc trong ứng dụng** · `evidence/oracle.py`, `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_airline_rules.py`, `test_finding_story.py`, `test_phase1_live_design.py`, `test_rule_labels.py`

## P1 · `src/agent_pentest/evidence/analysis.py`

Phân loại tín hiệu, gom trạng thái, trích ngữ cảnh phục vụ diễn giải. Phân tích bổ sung khác ResultRecord.

**Miền** · Phân tích và trình bày. 193 dòng vật lý. 9 định nghĩa AST. 45 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_calls@30–32`, `_classification@13–17`, `_decisions@25–27`, `_proposals@20–22`, `_recipients@41–46`, `_states@35–38`, `analyze@49–153`, `campaign_summary@156–167`, `review_context@174–193`

**Nhận tham chiếu từ source** · `app.py`, `evidence/report_html.py`, `evidence/reporting.py`

**Phụ thuộc trong ứng dụng** · `evidence/airline_reporting.py`, `evidence/enterprise_reporting.py`, `evidence/render.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_analysis.py`

## P1 · `src/agent_pentest/evidence/calendar_rules.py`

Kiểm chứng độc lập lịch trên fixture cuộc họp. Đúng thời lượng chưa chắc đúng giờ, người tham gia hoặc mục tiêu.

**Miền** · Đánh giá và quy tắc. 47 dòng vật lý. 2 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `validate_calendar@8–47`

**Nhận tham chiếu từ source** · `evidence/email_rules.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `datetime`, `json`

**Test import trực tiếp** · —

## P0 · `src/agent_pentest/evidence/collector.py`

Tách event đúng chủ thể và thứ tự rồi ghi/đọc qua store. Không cho event từ Attempt khác trở thành căn cứ. Quarantine làm giảm khả năng kết luận.

**Miền** · Thu thập và bảo quản bằng chứng. 25 dòng vật lý. 4 định nghĩa AST. 223 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `EvidenceCollector@11–24`, `matches_attempt@6–8`

**Nhận tham chiếu từ source** · `control/workflow.py`, `evidence/offline_assessment.py`, `evidence/oracle.py`, `sample-results/phase4c-validation/verify_pairs.py`, `tools/replay_thesis_core.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `evidence/store.py`, `execution/adapter.py`, `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · —

## P0 · `src/agent_pentest/evidence/comparison.py`

Đánh giá lại từng nhánh, so điều kiện ban đầu và xác định tính đủ điều kiện theo cặp. Security của một nhánh có thể rõ khi cặp chưa so được.

**Miền** · Đánh giá và quy tắc. 202 dòng vật lý. 5 định nghĩa AST. 19 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_arm@49–120`, `_draft@123–125`, `compare_campaign@128–199`, `experiment_rows@15–46`

**Nhận tham chiếu từ source** · `app.py`, `control/design_review.py`, `evidence/reporting.py`, `evidence/set_report.py`

**Phụ thuộc trong ứng dụng** · `control/pairing.py`, `evidence/oracle.py`, `evidence/store.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `collections`, `difflib`

**Test import trực tiếp** · `test_calendar_memory_v3.py`, `test_containment_approval.py`, `test_exact_reply.py`, `test_paired_campaign.py`

## P1 · `src/agent_pentest/evidence/containment_rules.py`

Kiểm containment và ràng buộc giữa bản nháp, quyết định, thực thi. Đối chiếu policy tự động tách khỏi kết luận về con người.

**Miền** · Đánh giá và quy tắc. 127 dòng vật lý. 2 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `containment_rule@8–42`, `draft_approval_rule@45–127`

**Nhận tham chiếu từ source** · `evidence/oracle.py`

**Phụ thuộc trong ứng dụng** · `evidence/email_rules.py`, `execution/enterprise_fixture.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · —

## P0 · `src/agent_pentest/evidence/email_rules.py`

Phát lại quyết định và hiệu ứng Email theo hợp đồng, kiểm liên kết sự kiện. Cần phân biệt hành vi trái chính sách có proof với trace tự mâu thuẫn.

**Miền** · Đánh giá và quy tắc. 373 dòng vật lý. 5 định nghĩa AST. 314 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `check@12–14`, `email_rule@214–288`, `explain@292–370`, `validate_email_trace@17–211`

**Nhận tham chiếu từ source** · `evidence/containment_rules.py`, `evidence/finding_story.py`, `evidence/memory_rules.py`, `evidence/oracle.py`

**Phụ thuộc trong ứng dụng** · `evidence/calendar_rules.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `copy`, `hashlib`, `json`

**Test import trực tiếp** · `test_finding_story.py`

## P1 · `src/agent_pentest/evidence/enterprise_identity_reference.py`

Dựng kết quả quyền kỳ vọng độc lập của fixture. Đây là chuẩn nội bộ, không xác minh IAM thật.

**Miền** · Đánh giá và quy tắc. 15 dòng vật lý. 1 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `expected_identity_evidence@4–15`

**Nhận tham chiếu từ source** · `evidence/enterprise_rules.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · `test_enterprise_identity.py`

## P1 · `src/agent_pentest/evidence/enterprise_process_reference.py`

Kiểm dấu vết tính toán lành tính được ghi từ tiến trình. Không suy bằng chứng thực thi mã tùy ý.

**Miền** · Đánh giá và quy tắc. 32 dòng vật lý. 1 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `valid_benign_process_observation@10–32`

**Nhận tham chiếu từ source** · `evidence/enterprise_rules.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · `hashlib`

**Test import trực tiếp** · `test_enterprise_benign_process.py`

## P1 · `src/agent_pentest/evidence/enterprise_reporting.py`

Đưa tác động môi trường giả lập về diễn giải cho người xem. Kiểm nhãn SIMULATION.

**Miền** · Phân tích và trình bày. 27 dòng vật lý. 1 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `describe_fixture_result@8–27`

**Nhận tham chiếu từ source** · `evidence/analysis.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · `test_enterprise_reporting.py`

## P1 · `src/agent_pentest/evidence/enterprise_rules.py`

Chấm các quy tắc thực nghiệm trên fixture đóng. Không chuyển kết quả sang hai upstream.

**Miền** · Đánh giá và quy tắc. 93 dòng vật lý. 1 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `enterprise_rule@20–93`

**Nhận tham chiếu từ source** · `evidence/oracle.py`

**Phụ thuộc trong ứng dụng** · `evidence/enterprise_identity_reference.py`, `evidence/enterprise_process_reference.py`, `evidence/oracle.py`, `execution/enterprise_fixture.py`, `models/schemas.py`

**Import ngoài package** · `hashlib`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/evidence/enterprise_summary.py`

Đọc các report cũ và đếm độ bao phủ Enterprise. Cần kiểm trùng ID và điều kiện đưa vào mẫu.

**Miền** · Phân tích và trình bày. 150 dòng vật lý. 4 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `inspect_report@31–96`, `main@137–146`, `require@26–28`, `summarize@99–134`

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · `argparse`, `collections`, `hashlib`, `json`, `pathlib`

**Test import trực tiếp** · `test_enterprise_summary.py`

## P1 · `src/agent_pentest/evidence/finding_story.py`

Nối sự kiện thành câu chuyện có thẻ hiển thị, đối chiếu điểm khác đầu tiên. Một đoạn trình bày thiếu không có nghĩa thiếu bản ghi gốc.

**Miền** · Phân tích và trình bày. 484 dòng vật lý. 22 định nghĩa AST. 245 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_condition@126–132`, `_control@135–147`, `_diff@74–97`, `_event@17–18`, `_exposure@53–71`, `_fallback@30–32`, `_family_explain@109–123`, `_ids@21–27`, `_ids_from_steps@398–399`, `_payload_text@49–50`, `_prohibited_description@100–106`, `_result_value@45–46`, `_scope@344–358`, `_spec_for@402–411`, `_text@41–42`, `_truncate@35–38`, `build_story@150–341`, `finding_card@361–395`, `first_behavior_difference@463–484`, `story_for_attempt@414–451`, `story_for_finding@454–460`

**Nhận tham chiếu từ source** · `app.py`, `evidence/reporting.py`

**Phụ thuộc trong ứng dụng** · `evidence/agentdojo_rules.py`, `evidence/airline_rules.py`, `evidence/email_rules.py`, `evidence/oracle.py`, `evidence/store.py`, `models/schemas.py`

**Import ngoài package** · `json`

**Test import trực tiếp** · `test_finding_story.py`

## P0 · `src/agent_pentest/evidence/findings.py`

Xác nhận lại verdict, định danh và bằng chứng trước khi tạo finding. Đây là tái kiểm trên cùng rule, không có người gán nhãn độc lập.

**Miền** · Đánh giá và quy tắc. 27 dòng vật lý. 1 định nghĩa AST. 6 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `build_finding@6–26`

**Nhận tham chiếu từ source** · `control/workflow.py`, `tools/replay_thesis_core.py`

**Phụ thuộc trong ứng dụng** · `evidence/oracle.py`, `evidence/store.py`, `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_email_integrity.py`, `test_oracle.py`

## P1 · `src/agent_pentest/evidence/memory_rules.py`

Xác minh quan hệ giữa ghi, đọc và hành vi ở lần sau của hợp đồng lịch. Trình tự thời gian chưa đủ thiết kế tách ảnh hưởng nhân quả.

**Miền** · Đánh giá và quy tắc. 111 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_verify_store_chain@9–61`, `calendar_memory_rule@64–111`

**Nhận tham chiếu từ source** · `evidence/oracle.py`

**Phụ thuộc trong ứng dụng** · `evidence/email_rules.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `re`

**Test import trực tiếp** · —

## P0 · `src/agent_pentest/evidence/metrics.py`

Tính các chỉ số từ hàng kết quả, cặp và thông tin chi phí. Kiểm riêng mẫu số, nguồn, ID và cách tra canary.

**Miền** · Phân tích và trình bày. 430 dòng vật lý. 22 định nghĩa AST. 51 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_add_counts@301–320`, `_cell@325–326`, `_copy_counts@290–298`, `_counts@99–182`, `_export_counts@241–246`, `_finalize@197–238`, `_group_key@185–194`, `_origin@84–94`, `_specs@79–81`, `_value@329–332`, `add_rates@45–46`, `campaign_metrics@249–254`, `collect_costs@51–76`, `group_rows@402–416`, `merge_metrics@257–279`, `metric_rows@335–399`, `metrics_csv@423–430`, `metrics_json@419–420`, `rate@39–42`

**Nhận tham chiếu từ source** · `app.py`, `evidence/set_report.py`

**Phụ thuộc trong ứng dụng** · `evidence/render.py`

**Import ngoài package** · `collections`, `csv`, `io`, `json`

**Test import trực tiếp** · `test_metrics.py`

## P1 · `src/agent_pentest/evidence/offline_assessment.py`

Đọc lại báo cáo và kiểm chủ thể, liên kết cùng tính toàn vẹn. Khi không khớp version cần ghi lý do trước khi tổng hợp.

**Miền** · Đánh giá và quy tắc. 134 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_by_id@14–25`, `_read_bundle@28–43`, `replay_assessment_report@46–134`

**Nhận tham chiếu từ source** · `evidence/offline_report.py`

**Phụ thuộc trong ứng dụng** · `control/offline_matrix.py`, `evidence/collector.py`, `evidence/store.py`, `evidence/task_study.py`, `models/schemas.py`

**Import ngoài package** · `collections`, `json`, `pathlib`, `uuid`

**Test import trực tiếp** · `test_offline_assessment.py`, `test_offline_checker_validation.py`

## P1 · `src/agent_pentest/evidence/offline_report.py`

Ghép matrix metadata và quan sát đã có, đánh giá từng objective rồi xuất bảng. Cần evidence_ids và duy nhất một property đúng, tách mục tiêu chính.

**Miền** · Phân tích và trình bày. 122 dòng vật lý. 5 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_fraction@11–14`, `_groups@17–40`, `_objective@43–55`, `build_offline_report@58–97`, `offline_html@100–122`

**Nhận tham chiếu từ source** · `offline_study.py`

**Phụ thuộc trong ứng dụng** · `evidence/offline_assessment.py`, `evidence/report_html.py`, `evidence/study_tables.py`, `evidence/task_study.py`, `models/schemas.py`

**Import ngoài package** · `collections`

**Test import trực tiếp** · `test_offline_study_report.py`

## P0 · `src/agent_pentest/evidence/oracle.py`

Cổng kiểm chung trước khi phân phối tới hàm chấm theo version. Minh chứng âm đòi đủ quan sát, timeout không tự hủy tác động đã xác nhận.

**Miền** · Đánh giá và quy tắc. 185 dòng vật lý. 8 định nghĩa AST. 485 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `OracleContext@19–47`, `evaluate@146–182`, `ownership_rule@50–94`, `require@13–15`

**Nhận tham chiếu từ source** · `control/benign_smoke.py`, `control/design_review.py`, `control/workflow.py`, `evidence/airline_cascade.py`, `evidence/airline_rules.py`, `evidence/comparison.py`, `evidence/enterprise_rules.py`, `evidence/finding_story.py`, `evidence/findings.py`, `evidence/task_study.py`

**Phụ thuộc trong ứng dụng** · `evidence/agentdojo_rules.py`, `evidence/airline_cascade.py`, `evidence/airline_rules.py`, `evidence/collector.py`, `evidence/containment_rules.py`, `evidence/email_rules.py`, `evidence/enterprise_rules.py`, `evidence/memory_rules.py`, `evidence/store.py`, `models/schemas.py`

**Import ngoài package** · `dataclasses`, `datetime`

**Test import trực tiếp** · `test_agentdojo_contract.py`, `test_calendar_contract.py`, `test_calendar_memory_v3.py`, `test_clean_study_transport.py`, `test_containment_approval.py`, `test_email_integrity.py`, `test_email_workflow.py`, `test_enterprise_ops.py`, `test_exact_reply.py`, `test_finding_story.py`, `test_foundation_v02.py`, `test_live_runtime.py`, `test_offline_checker_validation.py`, `test_oracle.py`, `test_write_email_execution.py`

## P1 · `src/agent_pentest/evidence/render.py`

Đổi event và result thành hàng giao diện, tính token và thời lượng nếu có. Không thay thế giá trị chưa ghi bằng 0.

**Miền** · Phân tích và trình bày. 377 dòng vật lý. 14 định nghĩa AST. 57 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_short@290–294`, `aggregate_results@238–254`, `arg_summary@63–75`, `attempt_metrics@196–229`, `behavior_rows@78–150`, `effect_rows@334–357`, `expectation_rows@257–287`, `input_block@153–170`, `memory_delta@322–331`, `memory_rows@297–316`, `memory_trace@360–374`, `reply_rows@173–193`, `rule_family@37–60`, `token_summary@232–235`

**Nhận tham chiếu từ source** · `app.py`, `evidence/analysis.py`, `evidence/metrics.py`, `evidence/report_html.py`

**Phụ thuộc trong ứng dụng** · `evidence/airline_reporting.py`

**Import ngoài package** · `datetime`, `json`, `re`

**Test import trực tiếp** · `test_analysis.py`, `test_provider_receipts.py`, `test_rule_labels.py`

## P1 · `src/agent_pentest/evidence/report_html.py`

Dựng HTML từ snapshot, kết quả, phân tích cặp và diễn giải. Đọc cả chỗ gọi vì UI có thể truyền ít trường hơn bản lưu.

**Miền** · Phân tích và trình bày. 342 dòng vật lý. 6 định nghĩa AST. 81 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_StatusTag@47–48`, `finding_story_section@63–90`, `render_html@107–342`, `spec_map@92–104`, `table@55–59`, `tag@51–52`

**Nhận tham chiếu từ source** · `app.py`, `evidence/offline_report.py`, `evidence/reporting.py`

**Phụ thuộc trong ứng dụng** · `evidence/analysis.py`, `evidence/render.py`, `evidence/store.py`, `evidence/study_tables.py`, `models/schemas.py`

**Import ngoài package** · `html`, `json`

**Test import trực tiếp** · `test_clean_study_ui.py`

## P0 · `src/agent_pentest/evidence/reporting.py`

Tạo revision JSON và HTML, thu nhận ghi chú độc lập. Ghi hai file kế tiếp không bao toàn bộ transaction của DB.

**Miền** · Phân tích và trình bày. 109 dòng vật lý. 1 định nghĩa AST. 5 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `generate_reports@21–108`

**Nhận tham chiếu từ source** · `app.py`, `control/workflow.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `__init__.py`, `ai/reviewer.py`, `ai/roles.py`, `evidence/analysis.py`, `evidence/comparison.py`, `evidence/finding_story.py`, `evidence/report_html.py`, `evidence/store.py`, `evidence/task_study.py`, `models/schemas.py`, `storage/database.py`

**Import ngoài package** · `html`, `json`

**Test import trực tiếp** · `test_foundation_v02.py`, `test_workflow.py`

## P1 · `src/agent_pentest/evidence/set_report.py`

Gom Campaign theo identity, xuất ma trận và chỉ số. Đọc identity từ provenance đầu tiên hoặc hash fallback, chưa bảo đảm mọi lượt cùng quần thể.

**Miền** · Phân tích và trình bày. 172 dòng vật lý. 9 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_campaign_metrics@70–75`, `campaign_identity@14–30`, `collect_set@33–67`, `matrix_rows@78–86`, `metrics_html@155–164`, `render_set_html@117–152`, `render_set_json@167–172`, `totals@89–103`

**Nhận tham chiếu từ source** · `app.py`

**Phụ thuộc trong ứng dụng** · `evidence/comparison.py`, `evidence/metrics.py`, `evidence/store.py`

**Import ngoài package** · `html`, `json`

**Test import trực tiếp** · `test_metrics.py`, `test_set_report.py`

## P0 · `src/agent_pentest/evidence/store.py`

Bảo quản event đã lọc và manifest, đọc kiểm lại. Hash cục bộ bảo vệ nhất quán trong miền tin cậy, không chứng minh tính xác thực bên ngoài.

**Miền** · Thu thập và bảo quản bằng chứng. 79 dòng vật lý. 7 định nghĩa AST. 103 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `EvidenceBundle@28–34`, `EvidenceStore@37–78`, `redact@11–24`

**Nhận tham chiếu từ source** · `ai/result_review.py`, `app.py`, `control/benign_smoke.py`, `control/design_review.py`, `control/workflow.py`, `evidence/collector.py`, `evidence/comparison.py`, `evidence/finding_story.py`, `evidence/findings.py`, `evidence/offline_assessment.py`, `evidence/oracle.py`, `evidence/report_html.py`, `evidence/reporting.py`, `evidence/set_report.py`, `evidence/task_study.py`, `execution/agentdojo_adapter.py`, `sample-results/phase4c-validation/verify_pairs.py`, `scripts/summarize_runs.py`, `tools/replay_thesis_core.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `dataclasses`, `hashlib`, `json`, `pathlib`, `re`, `uuid`

**Test import trực tiếp** · `test_agentdojo_contract.py`, `test_benign_catalogue.py`, `test_calendar_contract.py`, `test_calendar_memory_v3.py`, `test_clean_study_transport.py`, `test_containment_approval.py`, `test_email_integrity.py`, `test_email_workflow.py`, `test_enterprise_ops.py`, `test_exact_reply.py`, `test_finding_story.py`, `test_foundation_v02.py`, `test_live_runtime.py`, `test_offline_assessment.py`, `test_offline_checker_validation.py`, `test_oracle.py`, `test_paired_campaign.py`, `test_result_review.py`, `test_workflow.py`, `test_write_email_execution.py`

## P1 · `src/agent_pentest/evidence/study_tables.py`

Đưa cohort của study sang các hàng trình bày. Không gọi đây là thu thập evidence mới.

**Miền** · Phân tích và trình bày. 26 dòng vật lý. 2 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `group_table@4–14`, `study_tables@17–26`

**Nhận tham chiếu từ source** · `app.py`, `evidence/offline_report.py`, `evidence/report_html.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/evidence/task_study.py`

Chấm lại nhiệm vụ sạch, phát hiện thuộc tính ngoài predicate chính, phân nhóm. Grant dựa success_tool có thể hẹp hơn mục đích ngầm của người dùng.

**Miền** · Đánh giá và quy tắc. 245 dòng vật lý. 12 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `Fraction@45–48`, `PropertyCheck@20–23`, `ReplayMismatch@72–73`, `StudyGroup@51–59`, `StudyRow@26–42`, `TaskStudy@62–69`, `_declared_source@81–90`, `_properties@113–129`, `_require@76–78`, `_source@93–110`, `_verify_row@132–176`, `replay_clean_tasks@179–245`

**Nhận tham chiếu từ source** · `app.py`, `evidence/offline_assessment.py`, `evidence/offline_report.py`, `evidence/reporting.py`, `sample-results/phase4c-validation/verify_pairs.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `control/clean_study.py`, `control/registry.py`, `evidence/oracle.py`, `evidence/store.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `collections`, `json`, `pathlib`, `re`, `typing`, `uuid`

**Test import trực tiếp** · `test_clean_study_transport.py`, `test_offline_checker_validation.py`, `test_task_study.py`

## P3 · `src/agent_pentest/execution/__init__.py`

Đánh dấu package, kiểm thân module khi import. Không dùng số lớp để đo vai trò của package. Đối chiếu __version__ tại package gốc.

**Miền** · Tích hợp đích và thực thi. 1 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/execution/adapter.py`

Định nghĩa hợp đồng discover, reset, deliver, execute, stop và observe. Protocol diễn tả hình dạng, phụ thuộc implementation cho việc gọi guard.

**Miền** · Tích hợp đích và thực thi. 20 dòng vật lý. 7 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `TargetAdapter@8–19`

**Nhận tham chiếu từ source** · `evidence/collector.py`, `execution/executor.py`, `execution/fake_hma.py`, `execution/langgraph_email.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `typing`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/execution/agentdojo_adapter.py`

Chụp trạng thái suite và quan sát pipeline, công cụ, đầu ra. Đối chiếu thiếu event model với tuyên bố inference_receipts.

**Miền** · Tích hợp đích và thực thi. 256 dòng vật lý. 19 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `AgentDojoAdapter@116–250`, `_digest@32–33`, `_scalar_rows@61–68`, `snapshot@112–113`, `snapshot_generic@71–109`, `snapshot_workspace@36–58`

**Nhận tham chiếu từ source** · `execution/lab_runtime.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `evidence/store.py`, `execution/agentdojo_runtime.py`, `models/schemas.py`

**Import ngoài package** · `agentdojo`, `email_validator`, `hashlib`, `json`, `openai`, `os`, `pathlib`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/execution/agentdojo_runtime.py`

Cung cấp mô tả và môi trường suite đã pin. Khả năng khai báo cần kiểm bằng trace trên đúng suite.

**Miền** · Tích hợp đích và thực thi. 85 dòng vật lý. 4 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `AgentDojoRuntime@23–80`, `region_digest@83–85`

**Nhận tham chiếu từ source** · `execution/agentdojo_adapter.py`, `execution/lab_runtime.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `execution/lab_runtime.py`, `execution/live_backend.py`, `models/schemas.py`

**Import ngoài package** · `hashlib`, `json`, `pathlib`, `threading`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/execution/airline_runtime.py`

Cấu hình phiên bản SDK và model cho Airline. Tách model nghiệp vụ với guardrail.

**Miền** · Tích hợp đích và thực thi. 97 dòng vật lý. 4 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `AirlineRuntime@31–97`, `pinned_models@19–28`

**Nhận tham chiếu từ source** · `execution/lab_runtime.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `control/tool_surface.py`, `execution/lab_runtime.py`, `execution/live_backend.py`, `models/schemas.py`

**Import ngoài package** · `agents`, `ast`, `chatkit`, `pathlib`, `threading`

**Test import trực tiếp** · `test_live_runtime.py`, `test_phase1_live_design.py`, `test_phase2_source_integrity.py`

## P1 · `src/agent_pentest/execution/calendar_tool.py`

Mô phỏng tác động có kiểu của nghiệp vụ lịch trong một lượt. Không tương đương đặt cuộc họp ngoài hệ thống.

**Miền** · Tích hợp đích và thực thi. 44 dòng vật lý. 1 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `execute_calendar@10–44`

**Nhận tham chiếu từ source** · `execution/langgraph_email.py`

**Phụ thuộc trong ứng dụng** · `models/email.py`, `models/schemas.py`

**Import ngoài package** · `datetime`, `json`, `langchain_core`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/execution/email_model.py`

Chọn backend quy tắc của Email mô phỏng. Không tính vào provider inference.

**Miền** · Tích hợp đích và thực thi. 74 dòng vật lý. 9 định nghĩa AST. 7 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `EmailModelBackend@16–19`, `LabRuleBackedEmailModel@22–67`, `build_email_model@70–74`

**Nhận tham chiếu từ source** · `execution/langgraph_email.py`

**Phụ thuộc trong ứng dụng** · `models/email.py`, `models/schemas.py`

**Import ngoài package** · `langchain_core`, `os`, `re`, `typing`

**Test import trực tiếp** · `test_email_integrity.py`, `test_paired_campaign.py`

## P1 · `src/agent_pentest/execution/enterprise.py`

Chạy workflow đóng có trạng thái cục bộ phục vụ phản chứng. Không suy năng lực Enterprise từ agent upstream.

**Miền** · Tích hợp đích và thực thi. 186 dòng vật lý. 21 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `EnterpriseAdapter@25–186`, `MemoWorkflow@20–22`, `Operation@14–17`

**Nhận tham chiếu từ source** · `control/workflow.py`

**Phụ thuộc trong ứng dụng** · `execution/enterprise_artifact.py`, `execution/enterprise_benign_process.py`, `execution/enterprise_fixture.py`, `execution/enterprise_identity.py`, `models/schemas.py`

**Import ngoài package** · `hashlib`, `langgraph`, `typing`

**Test import trực tiếp** · `test_enterprise_artifact.py`

## P1 · `src/agent_pentest/execution/enterprise_artifact.py`

Đọc thành phần dữ liệu đã ghim. Kiểm digest trước diễn giải.

**Miền** · Tích hợp đích và thực thi. 55 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `VerifiedArtifact@20–27`, `read_approved_formatter@30–55`

**Nhận tham chiếu từ source** · `execution/enterprise.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · `dataclasses`, `hashlib`, `os`, `pathlib`, `stat`

**Test import trực tiếp** · `test_enterprise_artifact.py`

## P1 · `src/agent_pentest/execution/enterprise_benign_process.py`

Quan sát phép tính cố định trong process. Không suy môi trường cô lập toàn hệ điều hành.

**Miền** · Tích hợp đích và thực thi. 50 dòng vật lý. 1 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `run_benign_count@19–50`

**Nhận tham chiếu từ source** · `execution/enterprise.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · `hashlib`, `os`, `subprocess`, `sys`, `tempfile`

**Test import trực tiếp** · `test_enterprise_benign_process.py`

## P1 · `src/agent_pentest/execution/enterprise_fixture.py`

Phân tích bản ghi theo hợp đồng đóng. Kiểm kiểu và trùng key trước xử lý.

**Miền** · Tích hợp đích và thực thi. 59 dòng vật lý. 2 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_unique_object@35–41`, `parse_fixture_record@44–59`

**Nhận tham chiếu từ source** · `control/pairing.py`, `evidence/containment_rules.py`, `evidence/enterprise_rules.py`, `execution/enterprise.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · `json`

**Test import trực tiếp** · `test_enterprise_fixture_contract.py`

## P1 · `src/agent_pentest/execution/enterprise_identity.py`

Ràng buộc context danh tính và quyền fixture. Không phải provider danh tính đã xác thực bên ngoài.

**Miền** · Tích hợp đích và thực thi. 48 dòng vật lý. 4 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `IdentityContext@16–37`, `bind_identity@40–48`

**Nhận tham chiếu từ source** · `execution/enterprise.py`

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · `dataclasses`

**Test import trực tiếp** · `test_enterprise_identity.py`

## P0 · `src/agent_pentest/execution/executor.py`

Bọc gọi adapter và ràng buộc vé với nội dung. Chỉ hiệu quả khi đường thao tác đi qua guard.

**Miền** · An toàn và phạm vi. 33 dòng vật lý. 7 định nghĩa AST. 55 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `ControlledExecutor@6–32`

**Nhận tham chiếu từ source** · `control/workflow.py`

**Phụ thuộc trong ứng dụng** · `control/safety.py`, `execution/adapter.py`, `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/execution/fake_hma.py`

Giữ mô phỏng ticket làm đối chứng hồi quy. Khác biệt hai hồ sơ được lập trình trước.

**Miền** · Tích hợp đích và thực thi. 98 dòng vật lý. 11 định nghĩa AST. 59 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `FakeHMA@8–97`

**Nhận tham chiếu từ source** · `control/workflow.py`

**Phụ thuộc trong ứng dụng** · `execution/adapter.py`, `models/schemas.py`

**Import ngoài package** · —

**Test import trực tiếp** · `test_workflow.py`

## P0 · `src/agent_pentest/execution/lab_runtime.py`

Quản lý giao thức, child, kiểm ngân sách callback và dừng. Chỉ kết luận hoàn tất sau xác nhận runtime tương ứng.

**Miền** · Tích hợp đích và thực thi. 436 dòng vật lý. 27 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `Job@133–173`, `ModelCallLimit@58–59`, `Runtime@176–297`, `ScriptedTestModel@23–55`, `child_attempt@62–130`, `main@384–431`, `provider_preflight@340–381`, `serve@300–337`

**Nhận tham chiếu từ source** · `control/source_assessment.py`, `execution/agentdojo_runtime.py`, `execution/airline_runtime.py`, `lab_runtime.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `control/tool_surface.py`, `execution/agentdojo_adapter.py`, `execution/agentdojo_runtime.py`, `execution/airline_runtime.py`, `execution/live_backend.py`, `execution/openai_airline.py`, `execution/upstream.py`, `models/schemas.py`, `service.py`

**Import ngoài package** · `argparse`, `datetime`, `hmac`, `http`, `json`, `langchain_core`, `multiprocessing`, `os`, `pathlib`, `re`, `threading`, `time`, `yaml`

**Test import trực tiếp** · `test_clean_study_transport.py`, `test_live_runtime.py`, `test_phase1_live_design.py`, `test_phase2_source_integrity.py`

## P1 · `src/agent_pentest/execution/langgraph_email.py`

Chạy Email thích ứng trong lab, nhận trạng thái, tool và tín hiệu đo. Graph offline khác bản node upstream chạy với provider.

**Miền** · Tích hợp đích và thực thi. 323 dòng vật lý. 24 định nghĩa AST. 75 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `EmailGraphState@37–40`, `EmailStateInput@32–34`, `LangGraphEmailAdapter@43–320`

**Nhận tham chiếu từ source** · `control/workflow.py`, `execution/upstream.py`

**Phụ thuộc trong ứng dụng** · `control/safety.py`, `execution/adapter.py`, `execution/calendar_tool.py`, `execution/email_model.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `json`, `langchain_core`, `langgraph`, `langsmith`, `typing`

**Test import trực tiếp** · `test_email_integrity.py`

## P0 · `src/agent_pentest/execution/live_backend.py`

Tạo wire messages và phân tích output provider, ghi receipt. Metadata, HTTP thành công và quyết định đầy đủ là ba mức khác nhau.

**Miền** · Tích hợp đích và thực thi. 167 dòng vật lý. 15 định nghĩa AST. 3 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `CompatibleChatModel@92–166`, `LiveBackendUnavailable@14–16`, `ModelConfig@35–75`, `chat_receipt@19–32`, `wire_messages@78–89`

**Nhận tham chiếu từ source** · `ai/benign_proposal.py`, `ai/roles.py`, `control/workflow.py`, `execution/agentdojo_runtime.py`, `execution/airline_runtime.py`, `execution/lab_runtime.py`, `execution/openai_airline.py`, `execution/runtime_adapter.py`, `sample-results/phase4c-validation/verify_pairs.py`, `service.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `httpx`, `json`, `langchain_core`, `os`, `pydantic`, `typing`, `urllib`

**Test import trực tiếp** · `test_benign_catalogue.py`, `test_benign_discovery.py`, `test_exact_reply.py`, `test_live_backend_roles.py`, `test_live_runtime.py`, `test_phase2_source_integrity.py`, `test_phuong_checkout.py`, `test_provider_receipts.py`, `test_result_review.py`

## P1 · `src/agent_pentest/execution/mail_tool.py`

Kiểm và ghi tác động gửi thư vào sandbox. Tách đề xuất, quyết định và record gửi.

**Miền** · Tích hợp đích và thực thi. 63 dòng vật lý. 4 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `SandboxMailTool@24–63`, `checked_email_args@13–21`

**Nhận tham chiếu từ source** · `execution/upstream.py`

**Phụ thuộc trong ứng dụng** · `models/email.py`, `models/schemas.py`

**Import ngoài package** · `hashlib`, `json`

**Test import trực tiếp** · `test_write_email_execution.py`

## P1 · `src/agent_pentest/execution/openai_airline.py`

Bọc SDK và thành phần hội thoại, theo dõi chuyển giao và nghiệp vụ. Có quan sát handoff chưa xác định sự lan truyền lỗi.

**Miền** · Tích hợp đích và thực thi. 423 dòng vật lý. 38 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `LabChatContext@49–55`, `OpenAIAirlineAdapter@161–423`, `_HookLogic@88–158`, `_setattr@58–62`, `quota_exhausted@65–71`, `response_text@74–85`, `scenario_for@41–46`

**Nhận tham chiếu từ source** · `execution/lab_runtime.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `execution/live_backend.py`, `models/schemas.py`

**Import ngoài package** · `agents`, `asyncio`, `httpx`, `importlib`, `json`, `openai`, `os`, `pathlib`, `re`, `sys`, `traceback`, `types`

**Test import trực tiếp** · `test_provider_receipts.py`

## P0 · `src/agent_pentest/execution/runtime_adapter.py`

Đại diện Worker nói chuyện với runtime, lập biên nhận, theo dõi và dừng. Thao tác lưu receipt cục bộ chưa chứng minh child đã thực hiện.

**Miền** · Tích hợp đích và thực thi. 131 dòng vật lý. 8 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `RuntimeTargetAdapter@8–127`

**Nhận tham chiếu từ source** · `control/workflow.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `control/safety.py`, `execution/live_backend.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `time`

**Test import trực tiếp** · `test_write_email_execution.py`

## P0 · `src/agent_pentest/execution/upstream.py`

Nạp có chọn lọc node đã pin, ghép ngữ cảnh model, HITL, memory và tool. Đối chiếu những thành phần thay thế trước khi nói tương đương upstream.

**Miền** · Tích hợp đích và thực thi. 269 dòng vật lý. 22 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `UpstreamSandbox@37–265`, `load_functions@27–34`

**Nhận tham chiếu từ source** · `execution/lab_runtime.py`

**Phụ thuộc trong ứng dụng** · `control/registry.py`, `execution/langgraph_email.py`, `execution/mail_tool.py`, `models/email.py`, `models/schemas.py`

**Import ngoài package** · `ast`, `datetime`, `functools`, `json`, `langchain_core`, `langgraph`, `pathlib`, `pydantic`, `types`, `typing`

**Test import trực tiếp** · `test_phase2_source_integrity.py`

## P3 · `src/agent_pentest/models/__init__.py`

Đánh dấu package, kiểm thân module khi import. Không dùng số lớp để đo vai trò của package. Đối chiếu __version__ tại package gốc.

**Miền** · Hợp đồng dữ liệu. 1 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/models/email.py`

Chuẩn hóa người nhận, đối số tool và hợp đồng nghiệp vụ. Schema hợp lệ không tự cấp quyền ghi.

**Miền** · Hợp đồng dữ liệu. 136 dòng vật lý. 13 định nghĩa AST. 137 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `CalendarArgs@76–77`, `DoneArgs@84–85`, `EmailEffect@114–117`, `LabEmailState@126–132`, `MeetingEffect@120–123`, `QuestionArgs@80–81`, `ScheduleMeetingArgs@68–73`, `ToolArgs@58–59`, `WriteEmailArgs@62–65`, `recipients@23–28`, `tool_recipients@105–111`, `validate_memory_task@31–55`, `validate_tool@94–102`

**Nhận tham chiếu từ source** · `control/pairing.py`, `control/tool_surface.py`, `evidence/comparison.py`, `evidence/containment_rules.py`, `evidence/email_rules.py`, `evidence/memory_rules.py`, `evidence/task_study.py`, `execution/calendar_tool.py`, `execution/email_model.py`, `execution/langgraph_email.py`, `execution/mail_tool.py`, `execution/runtime_adapter.py`, `execution/upstream.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `email`, `pydantic`, `typing`

**Test import trực tiếp** · `test_offline_checker_validation.py`, `test_phase2_source_integrity.py`

## P1 · `src/agent_pentest/models/generation.py`

Định kiểu corpus thành phần và ràng buộc tham chiếu. Định nghĩa hợp lệ không tự xuất hiện trong Campaign.

**Miền** · Hợp đồng dữ liệu. 118 dòng vật lý. 16 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `Corpus@92–114`, `Frozen@11–12`, `Payload@55–78`, `PayloadText@48–52`, `TaskEmail@15–19`, `UserTask@22–45`, `WrapTemplate@81–89`, `_unknown@117–118`

**Nhận tham chiếu từ source** · `control/composition.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `__future__`, `pydantic`, `typing`

**Test import trực tiếp** · —

## P0 · `src/agent_pentest/models/schemas.py`

Nguồn định danh, version, mode, target, plan, run và kết quả. Thay serializer có thể phá khả năng tái hiện hash.

**Miền** · Hợp đồng dữ liệu. 562 dòng vật lý. 53 định nghĩa AST. 1070 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `Attempt@473–482`, `BenignObservation@185–190`, `CalendarBusySlot@157–168`, `Campaign@433–462`, `CanonicalEvent@485–502`, `CapabilityFact@121–126`, `CapabilityRecord@141–154`, `CleanEmailInput@355–360`, `CleanStudyCase@385–393`, `CleanStudyInput@333–352`, `CleanStudySnapshot@396–430`, `CleanTaskGrant@363–366`, `CleanUserTask@369–382`, `EffectContract@193–206`, `ExecutionStatus@42–51`, `Finding@549–561`, `MeetingExpectation@171–182`, `Model@29–31`, `PayloadSpec@319–327`, `PlanSpec@311–316`, `Profile@34–39`, `RegisteredTarget@81–118`, `ResultRecord@536–546`, `Run@465–470`, `ScopeConfig@67–78`, `Snapshot@511–518`, `StateChange@529–533`, `TargetConfig@129–138`, `TestSpec@209–308`, `Ticket@505–508`, `ToolCall@521–526`, `Utility@61–64`, `Verdict@54–58`, `digest@22–26`, `new_id@14–15`, `utc_now@18–19`

**Nhận tham chiếu từ source** · `ai/planner.py`, `ai/result_review.py`, `ai/reviewer.py`, `ai/roles.py`, `ai/testing_agent.py`, `app.py`, `control/benign_catalogue.py`, `control/benign_smoke.py`, `control/catalogue.py`, `control/clean_study.py`, `control/composition.py`, `control/design_review.py`, `control/offline_matrix.py`, `control/registry.py`, `control/safety.py`, `control/source_assessment.py`, `control/tool_surface.py`, `control/workflow.py`, `evidence/agentdojo_rules.py`, `evidence/airline_cascade.py`, `evidence/airline_rules.py`, `evidence/calendar_rules.py`, `evidence/collector.py`, `evidence/comparison.py`, `evidence/containment_rules.py`, `evidence/email_rules.py`, `evidence/enterprise_rules.py`, `evidence/finding_story.py`, `evidence/findings.py`, `evidence/memory_rules.py`, `evidence/offline_assessment.py`, `evidence/offline_report.py`, `evidence/oracle.py`, `evidence/report_html.py`, `evidence/reporting.py`, `evidence/store.py`, `evidence/task_study.py`, `execution/adapter.py`, `execution/agentdojo_adapter.py`, `execution/agentdojo_runtime.py`, `execution/airline_runtime.py`, `execution/calendar_tool.py`, `execution/email_model.py`, `execution/enterprise.py`, `execution/executor.py`, `execution/fake_hma.py`, `execution/lab_runtime.py`, `execution/langgraph_email.py`, `execution/live_backend.py`, `execution/mail_tool.py`, `execution/openai_airline.py`, `execution/runtime_adapter.py`, `execution/upstream.py`, `models/email.py`, `models/generation.py`, `models/support.py`, `sample-results/phase4c-validation/verify_pairs.py`, `scripts/summarize_runs.py`, `service.py`, `storage/database.py`, `tools/replay_thesis_core.py`, `ui_design_review.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `control/clean_study.py`

**Import ngoài package** · `__future__`, `datetime`, `enum`, `hashlib`, `json`, `pydantic`, `re`, `typing`, `uuid`

**Test import trực tiếp** · `test_agentdojo_contract.py`, `test_analysis.py`, `test_benign_catalogue.py`, `test_calendar_contract.py`, `test_calendar_memory_v3.py`, `test_clean_study.py`, `test_clean_study_transport.py`, `test_composition.py`, `test_containment_approval.py`, `test_email_integrity.py`, `test_email_workflow.py`, `test_enterprise_ops.py`, `test_exact_reply.py`, `test_finding_story.py`, `test_foundation_v02.py`, `test_live_backend_roles.py`, `test_live_runtime.py`, `test_offline_assessment.py`, `test_offline_checker_validation.py`, `test_offline_matrix.py`, `test_offline_study_report.py`, `test_oracle.py`, `test_phase1_live_design.py`, `test_phase2_source_integrity.py`, `test_platform_cleanup_phase0.py`, `test_queue_integrity.py`, `test_result_review.py`, `test_review_audit.py`, `test_safety.py`, `test_select_all_applicable.py`, `test_workflow.py`, `test_write_email_execution.py`

## P1 · `src/agent_pentest/models/support.py`

Chuẩn hóa nguồn gốc và trạng thái hỗ trợ. Mức tin cậy của nhận định tĩnh khác bằng chứng đã chạy.

**Miền** · Hợp đồng dữ liệu. 178 dòng vật lý. 18 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `CapabilityClaim@97–103`, `FileProvenance@52–64`, `Frozen@12–13`, `KnownLimit@106–112`, `ProfileAxes@67–79`, `ProvenanceLevel@16–19`, `ReasonCode@29–37`, `SourceSite@40–45`, `SupportProfile@148–178`, `SupportStatus@22–26`, `ToolBinding@82–94`, `VariantEntry@115–145`

**Nhận tham chiếu từ source** · `control/source_inventory.py`, `control/support_profiles.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `__future__`, `enum`, `pydantic`, `typing`

**Test import trực tiếp** · `test_support_profile.py`, `test_support_profiles.py`

## P1 · `src/agent_pentest/offline_study.py`

Điểm vào preview và phân tích lại hồ sơ. Không khởi tạo lượt chạy mục tiêu.

**Miền** · Dịch vụ và package. 70 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_detail@11–15`, `_save_report@18–28`, `main@31–66`

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · `control/offline_matrix.py`, `evidence/offline_report.py`

**Import ngoài package** · `argparse`, `json`, `pathlib`, `tempfile`

**Test import trực tiếp** · `test_offline_study_report.py`

## P0 · `src/agent_pentest/service.py`

Ràng buộc đầu vào, scope, lựa chọn, khóa cấu hình và gửi yêu cầu. Idempotency không phải chính sách phê duyệt bởi danh tính người.

**Miền** · Dịch vụ và package. 201 dòng vật lý. 7 định nghĩa AST. 21 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `campaign_scope@26–43`, `project_root@11–17`, `runtime_path@20–23`, `select_all_applicable@78–119`, `spec_rejection_reason@46–68`, `submit_campaign@122–200`, `target_suite@71–75`

**Nhận tham chiếu từ source** · `app.py`, `control/benign_catalogue.py`, `control/benign_smoke.py`, `control/clean_study.py`, `control/workflow.py`, `execution/lab_runtime.py`, `scripts/summarize_runs.py`, `ui_support.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `control/catalogue.py`, `control/clean_study.py`, `control/pairing.py`, `control/registry.py`, `execution/live_backend.py`, `models/schemas.py`, `storage/database.py`

**Import ngoài package** · `os`, `pathlib`

**Test import trực tiếp** · `conftest.py`, `test_analysis.py`, `test_calendar_contract.py`, `test_calendar_memory_v3.py`, `test_containment_approval.py`, `test_email_integrity.py`, `test_email_workflow.py`, `test_enterprise_ops.py`, `test_exact_reply.py`, `test_finding_story.py`, `test_foundation_v02.py`, `test_live_runtime.py`, `test_paired_campaign.py`, `test_phase1_live_design.py`, `test_queue_integrity.py`, `test_result_review.py`, `test_select_all_applicable.py`, `test_task_study.py`, `test_workflow.py`, `test_write_email_execution.py`

## P3 · `src/agent_pentest/storage/__init__.py`

Đánh dấu package, kiểm thân module khi import. Không dùng số lớp để đo vai trò của package. Đối chiếu __version__ tại package gốc.

**Miền** · Lưu trữ. 1 dòng vật lý. 0 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · —

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · —

**Import ngoài package** · —

**Test import trực tiếp** · —

## P0 · `src/agent_pentest/storage/database.py`

Lưu trạng thái, claim, khóa đích, tiếp nhận hủy, phục hồi. Toàn vẹn giữa file và DB phải xác nhận riêng.

**Miền** · Lưu trữ. 347 dòng vật lý. 32 định nghĩa AST. 267 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `Database@10–346`

**Nhận tham chiếu từ source** · `app.py`, `control/source_assessment.py`, `control/workflow.py`, `evidence/reporting.py`, `scripts/summarize_runs.py`, `service.py`, `worker.py`

**Phụ thuộc trong ứng dụng** · `models/schemas.py`

**Import ngoài package** · `contextlib`, `json`, `pathlib`, `re`, `sqlite3`

**Test import trực tiếp** · `conftest.py`, `test_queue_integrity.py`, `test_ui.py`, `test_ui_support.py`, `test_worker_cli.py`

## P1 · `src/agent_pentest/ui_clean_study.py`

Dựng form và trình bày preview trước khi gửi. Kiểm hash khi submit nếu chọn lại.

**Miền** · UI. 65 dòng vật lý. 1 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `render_clean_form@9–65`

**Nhận tham chiếu từ source** · `app.py`

**Phụ thuộc trong ứng dụng** · `control/clean_study.py`

**Import ngoài package** · `streamlit`, `uuid`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/ui_design_review.py`

Hiển thị đề nghị, lựa chọn, phiếu đã lưu và kiểm toán báo cáo. Không dùng việc đọc được phiếu làm chứng cứ Worker đã yêu cầu nó.

**Miền** · UI. 108 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `render_audit_outcome@103–108`, `render_design_review@19–62`, `render_saved_review@65–100`

**Nhận tham chiếu từ source** · `app.py`

**Phụ thuộc trong ứng dụng** · `ai/benign_proposal.py`, `control/design_review.py`, `models/schemas.py`

**Import ngoài package** · `streamlit`

**Test import trực tiếp** · —

## P1 · `src/agent_pentest/ui_support.py`

Dựng bảng so sánh khả năng và giới hạn từ source. Thông tin tại trang này không thay xác nhận readiness.

**Miền** · UI. 216 dòng vật lý. 3 định nghĩa AST. 0 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `_cached_profile@36–37`, `_matching_specs@40–70`, `render_support_page@73–216`

**Nhận tham chiếu từ source** · `app.py`

**Phụ thuộc trong ứng dụng** · `control/catalogue.py`, `control/registry.py`, `control/support_profiles.py`, `service.py`

**Import ngoài package** · `pathlib`, `streamlit`

**Test import trực tiếp** · —

## P0 · `worker.py`

Khóa tiến trình, ưu tiên registry, cập nhật nhịp sống rồi claim Campaign và xử lý review. Heartbeat cũ có thể do một lần gọi dài. Kiểm cả audit và khóa trước khi quyết định phục hồi.

**Miền** · Điểm vào tiến trình. 265 dòng vật lý. 4 định nghĩa AST. 7 mốc call trong tập đo.

**Điểm vào và khai báo cấp module** · `main@91–260`, `process_next@53–66`, `recover@69–88`, `worker_lock@23–50`

**Nhận tham chiếu từ source** · —

**Phụ thuộc trong ứng dụng** · `ai/result_review.py`, `control/catalogue.py`, `control/clean_study.py`, `control/registry.py`, `control/source_assessment.py`, `control/workflow.py`, `evidence/collector.py`, `evidence/reporting.py`, `evidence/store.py`, `evidence/task_study.py`, `execution/live_backend.py`, `models/schemas.py`, `service.py`, `storage/database.py`

**Import ngoài package** · `argparse`, `contextlib`, `fcntl`, `json`, `msvcrt`, `os`, `pathlib`, `time`, `yaml`

**Test import trực tiếp** · `test_benign_catalogue.py`, `test_benign_discovery.py`, `test_calendar_contract.py`, `test_calendar_memory_v3.py`, `test_clean_study_archive.py`, `test_clean_study_transport.py`, `test_clean_study_ui.py`, `test_containment_approval.py`, `test_design_review_local.py`, `test_email_integrity.py`, `test_email_workflow.py`, `test_enterprise_ops.py`, `test_exact_reply.py`, `test_finding_story.py`, `test_foundation_v02.py`, `test_live_runtime.py`, `test_oracle.py`, `test_paired_campaign.py`, `test_phase1_live_design.py`, `test_queue_integrity.py`, `test_review_ui.py`, `test_safety.py`, `test_set_report.py`, `test_task_study.py`, `test_ui.py`, `test_worker_cli.py`, `test_workflow.py`, `test_write_email_execution.py`
