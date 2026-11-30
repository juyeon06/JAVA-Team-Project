package JAVATEAM;
import javax.swing.*;
import javax.swing.table.DefaultTableCellRenderer;
import javax.swing.table.DefaultTableModel;
import java.awt.*;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import java.net.URI;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * MAIN_SEARCH- 상품 검색
 * 상품명 키워드를 입력하면 (공백/특수문자 정리 후) 당근마켓·번개장터에서 실제로 검색해서
 * 플랫폼별 가격 비교표와 전체 매물 목록(출처 플랫폼 표시)을 보여줌
 * 검색 대상 플랫폼은 MAIN_FILTER 가 저장한 선택값을 쓴다.
 */
public class Mainframe extends JFrame {
    private final JTextField field = new JTextField(26);
    private final JLabel platformLabel = new JLabel();
    private final JLabel status = new JLabel("검색어를 입력하세요.");
    private final JComboBox<String> conditionBox =
            new JComboBox<>(new String[]{
                    "새상품",
                    "거의 새상품",
                    "사용감 적음",
                    "사용감 있음",
                    "하자 있음"
            });
    private final JTextArea analysisArea =
            new JTextArea(8, 50);
    

   
    		
    
    private final DefaultTableModel itemModel = new DefaultTableModel(
            new String[]{"플랫폼(출처)", "지역","상품명","가격(원)",}, 0) {
        @Override public boolean isCellEditable(int r, int c) { return false; }
        @Override 
        public Class<?> getColumnClass(int c) {
        	return c == 3 ? Integer.class :
        		String.class;
        }
    };
    private final JTable itemTable = new JTable(itemModel);
    private final List<product> shown = new ArrayList<>();

    private static class Fetch {
        final List<String> order = new ArrayList<>();
        final Map<String, List<product>> data = new LinkedHashMap<>();
        final Map<String, String> errors = new LinkedHashMap<>();
    }

    public Mainframe() {
        super("중고장터 시세확인 - 상품 검색");
        setDefaultCloseOperation(DISPOSE_ON_CLOSE);
        setSize(900, 650);
        setLocationRelativeTo(null);
        setLayout(new BorderLayout(8, 8));

        // ----- 상단: 검색창 + (다른 기능 창 열기) -----
        JButton searchBtn = new JButton("검색");
        JPanel row1 = new JPanel(new FlowLayout(FlowLayout.LEFT));
        row1.add(new JLabel("상품명:"));
        row1.add(field);
        row1.add(searchBtn);

        JButton filterBtn = new JButton("플랫폼 선택");
        JButton recentBtn = new JButton("최근 검색어");
        JButton trendBtn = new JButton("인기 검색어");
        filterBtn.addActionListener(e -> new Filter().setVisible(true));
        recentBtn.addActionListener(e -> new Recent().setVisible(true));
        trendBtn.addActionListener(e -> new Trend().setVisible(true));
        JPanel row2 = new JPanel(new FlowLayout(FlowLayout.LEFT));
        row2.add(filterBtn);
        row2.add(recentBtn);
        row2.add(trendBtn);
        row2.add(platformLabel);
        row2.add(new JLabel("상품 상태"));
        row2.add(conditionBox);
      

        JPanel top = new JPanel();
        top.setLayout(new BoxLayout(top, BoxLayout.Y_AXIS));
        top.setBorder(BorderFactory.createEmptyBorder(8, 8, 0, 8));
        top.add(row1);
        top.add(row2);
        add(top, BorderLayout.NORTH);

        // ----- 중앙: 플랫폼별 가격 비교표 + 전체 매물 목록 -----
        
      
        itemTable.getColumnModel().getColumn(0).setCellRenderer(platformRenderer());
        itemTable.getColumnModel().getColumn(3).setCellRenderer(new DefaultTableCellRenderer() {
            { setHorizontalAlignment(RIGHT); }
            @Override protected void setValue(Object v) {
                setText(v instanceof Integer n ? String.format("%,d", n) : String.valueOf(v));
            }
        });
        itemTable.getColumnModel().getColumn(3).setPreferredWidth(120);
        itemTable.addMouseListener(new MouseAdapter() {
            @Override public void mouseClicked(MouseEvent e) {
                int row = itemTable.getSelectedRow();
                if (e.getClickCount() == 2 && row >= 0 && row < shown.size() && !shown.get(row).url().isEmpty()) {
                    try { Desktop.getDesktop().browse(URI.create(shown.get(row).url())); }
                    catch (Exception ex) { status.setText("링크를 열 수 없습니다."); }
                }
            }
        });
        JScrollPane itemScroll = new JScrollPane(itemTable);
        itemScroll.setBorder(BorderFactory.createTitledBorder("검색된 매물 (가격 낮은 순 / 더블클릭하면 해당 상품 페이지 열기)"));

        JPanel center = new JPanel(new BorderLayout(0, 6));
        analysisArea.setEditable(false);

        JScrollPane analysisScroll =
                new JScrollPane(analysisArea);

        analysisScroll.setBorder(
                BorderFactory.createTitledBorder("시세 분석 결과"));
        center.setBorder(BorderFactory.createEmptyBorder(0, 8, 0, 8));
        analysisArea.setEditable(false);
        analysisArea.setLineWrap(true);
        analysisArea.setWrapStyleWord(true);

      
        center.add(
                analysisScroll,
                BorderLayout.NORTH
        );
        
        

       
        center.add(itemScroll, BorderLayout.CENTER);
        add(center, BorderLayout.CENTER);
 
        status.setBorder(BorderFactory.createEmptyBorder(0, 10, 8, 10));
        add(status, BorderLayout.SOUTH);

        // ----- 이벤트 -----
        searchBtn.addActionListener(e -> doSearch(field.getText()));;
        field.addActionListener(e -> doSearch(field.getText()));
        // MAIN_FILTER 에서 선택을 바꾸고 돌아오면 표시 갱신
        addWindowListener(new WindowAdapter() {
            @Override public void windowActivated(WindowEvent e) { showPlatforms(); }
        });
        showPlatforms();
    }

    /** 최근/인기 검색어 창에서 키워드를 눌렀을 때: 새 검색 창을 열고 바로 검색 */
    public static void open(String keyword) {
        Mainframe w = new Mainframe();
        w.setVisible(true);
        w.field.setText(keyword);
        w.doSearch(keyword);
    }

    private void showPlatforms() {
        platformLabel.setText("  검색 대상: " + String.join(", ", Filter.loadSelected()));
    }

    /** 키워드 정리: 특수문자 → 공백, 연속 공백 1칸, 앞뒤 공백 제거. 비어 있으면 IllegalArgumentException */
    public static String sanitize(String raw) {
        if (raw == null) throw new IllegalArgumentException("검색어를 입력하세요.");
        String k = raw.replaceAll("[^\\p{L}\\p{N}\\s]", " ")
                      .replaceAll("\\s+", " ")
                      .trim();
        if (k.isEmpty())
            throw new IllegalArgumentException("검색어를 입력하세요. (공백/특수문자만으로는 검색할 수 없습니다)");
      
        return k.length() > 50 ? k.substring(0, 50) : k;
    }

    private void doSearch(String raw) {
        final String kw;
        try {
            kw = sanitize(raw);
        } catch (IllegalArgumentException ex) {
            JOptionPane.showMessageDialog(this, ex.getMessage(), "입력 오류", JOptionPane.WARNING_MESSAGE);
            return;
        }
        field.setText(kw);
        final List<String> platforms = Filter.loadSelected();
        showPlatforms();
        Recent.record(kw);
        Trend.record(kw);
        status.setText("'" + kw + "' 검색 중... (" + String.join(", ", platforms) + " / 몇 초 걸릴 수 있습니다)");

        new SwingWorker<Fetch, Void>() {
            @Override protected Fetch doInBackground() {
                Fetch f = new Fetch();
                f.order.addAll(platforms);
                for (String p : platforms) {

                    try {

                        List<product> list =
                                Daangnclient.search(kw);

                        f.data.put(p, list);

                    } catch (Exception e) {

                        f.errors.put(
                                p,
                                e.getMessage() == null
                                        ? e.toString()
                                        : e.getMessage()
                        );
                    }
                }

                return f;
            }
            @Override protected void done() {
                try { render(kw, get()); }
                catch (Exception e) { status.setText("검색 중 오류: " + e.getMessage()); }
            }
        }.execute();
    }

    private void render(String kw, Fetch f) {

        itemModel.setRowCount(0);
        shown.clear();

        List<product> all = new ArrayList<>();

        for (String pf : f.order) {

            if (f.errors.containsKey(pf))
                continue;

            List<product> list = f.data.get(pf);

            if (list != null)
                all.addAll(list);
        }

        int sum = 0;

        for(product p : all){
            sum += p.price();
        }

        int avg =
                all.isEmpty()
                ? 0
                : sum / all.size();

        String condition =
                conditionBox.getSelectedItem().toString();

        double rate;

        switch(condition){

            case "새상품":
                rate = 1.0;
                break;

            case "거의 새상품":
                rate = 0.95;
                break;

            case "사용감 적음":
                rate = 0.90;
                break;

            case "사용감 있음":
                rate = 0.80;
                break;

            default:
                rate = 0.70;
        }

        int recommendPrice =
                (int)(avg * rate);

        all.sort(Comparator.comparingInt(product::price));

        for(product p : all){

            shown.add(p);

            itemModel.addRow(new Object[]{
                    p.platform(),
                    p.region(),
                    p.name(),
                    p.price(),
                    p.dateText()
            });
        }

        analysisArea.setText(
                "검색어 : " + kw +
                "\n\n검색 매물 수 : " + all.size() + "건" +
                "\n\n평균 시세 : " + String.format("%,d", avg) + "원" +
                "\n\n선택 상태 : " + condition +
                "\n\n권장 판매가 : " + String.format("%,d", recommendPrice) + "원"
        );

        status.setText("'" + kw + "' 검색 결과 : " + all.size() + "건");
    }
                
   
    private static String fmt(int n) { return String.format("%,d", n); }

    private static DefaultTableCellRenderer platformRenderer() {
        return new DefaultTableCellRenderer() {
            @Override
            public Component getTableCellRendererComponent(
                    JTable t,
                    Object v,
                    boolean sel,
                    boolean foc,
                    int r,
                    int c) {
            	Component comp =
                        super.getTableCellRendererComponent(
                                t, v, sel, foc, r, c);
                if (!sel) {
                	comp.setForeground(Color.BLACK);
                }
                   
                return comp;
            }
        };
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> new Mainframe().setVisible(true));
    }
};
