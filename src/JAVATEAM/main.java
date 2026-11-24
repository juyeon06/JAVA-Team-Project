package JAVATEAM;
import javax.swing.*;
public class main {
    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> {
            // 메인 화면을 담당하는 별도의 프레임 클래스 호출
            new Mainframe().setVisible(true);
        });
    }
}
