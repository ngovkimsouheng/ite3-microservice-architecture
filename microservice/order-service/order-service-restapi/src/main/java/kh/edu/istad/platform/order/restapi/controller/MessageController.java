package kh.edu.istad.platform.order.restapi.controller;

import kh.edu.istad.platform.order.domain.usecase.MessagePublishUseCase;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

import java.util.Map;
import java.util.Objects;

@RestController
@RequestMapping("/api/messages")
@RequiredArgsConstructor
public class MessageController {
    //    Call input port
    private final MessagePublishUseCase messagePublishUseCase;

    @ResponseStatus(HttpStatus.ACCEPTED)
    @PostMapping
    public Mono<Map<String, String>> publishMessage(@RequestParam String message){
        messagePublishUseCase.execute(message);
        return Mono.just(Map.of("message", "Message published successfully"));
    }


}
