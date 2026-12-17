package kh.edu.istad.platform.order.domain.usecase;

import kh.edu.istad.platform.order.domain.port.out.message.MessagePublisher;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;


//implicit port (input port) (trigger doy message controller
@Component
@RequiredArgsConstructor
@Slf4j
public class MessagePublishUseCase {

    private final MessagePublisher messagePublisher;

//    public MessagePublishUseCase(MessagePublisher messagePublisher) {
//        this.messagePublisher = messagePublisher;
//    }

    public void execute(String message) {
        messagePublisher.publish(message);
    }
}
